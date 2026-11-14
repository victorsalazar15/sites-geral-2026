from flask import (
    Flask, render_template, request, redirect, url_for,
    jsonify, send_from_directory, Blueprint, session, g, make_response, send_file
)
from db import conectar
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta, date
import random
import os, platform, subprocess, traceback
import mysql.connector
from PIL import Image
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from routes.diplomas import diplomas_bp, historicos_bp, diplomas_alias_bp, aluno_static_bp
from routes.declaracao import declaracao_bp, declaracao_alias_bp
from routes.historico_gerar import historico_gerar_bp

from werkzeug.middleware.proxy_fix import ProxyFix


# =============================================================================
# Configuração básica do Flask
# =============================================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    static_folder=os.path.join(BASE_DIR, 'static'),
    static_url_path='/aluno/static',
    template_folder=os.path.join(BASE_DIR, 'templates')
)

app.secret_key = 'chave-secreta-bem-forte'
app.permanent_session_lifetime = timedelta(minutes=30)
app.register_blueprint(diplomas_bp)
app.register_blueprint(historicos_bp)
app.register_blueprint(declaracao_bp)
app.register_blueprint(declaracao_alias_bp)
app.register_blueprint(diplomas_alias_bp)
app.register_blueprint(aluno_static_bp)
app.register_blueprint(historico_gerar_bp)
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
app.config['PREFERRED_URL_SCHEME'] = 'https'


def asset_version(rel_path):
    """
    Timestamp de modificação de um arquivo em static/, pra usar como "?v=" nos
    links de CSS/JS (ver templates/editar.html). O nginx serve estático com
    "expires 30d" — sem isso, o navegador continua usando a versão em cache
    depois de um deploy, mesmo com o arquivo já atualizado no servidor.
    """
    try:
        return int(os.path.getmtime(os.path.join(app.static_folder, rel_path)))
    except OSError:
        return 0


app.jinja_env.globals['asset_version'] = asset_version


@app.template_filter('data_br')
def data_br(valor):
    """Formata uma data (date, datetime ou string 'YYYY-MM-DD') como 'DD/MM/AAAA'."""
    if not valor:
        return ''
    if hasattr(valor, 'strftime'):
        return valor.strftime('%d/%m/%Y')
    s = str(valor).strip()
    m = re.match(r'^(\d{4})-(\d{2})-(\d{2})', s)
    if m:
        ano, mes, dia = m.groups()
        return f'{dia}/{mes}/{ano}'
    return s

# =============================================================================
# Autenticação compartilhada com o painel (permanecer_logado)
# =============================================================================

LOGIN_URL = "https://painel.diretordiploma.com/page_privada/login.php"

# =============================================================================
# Autenticação removida - acesso livre no Flask
# =============================================================================

LOGIN_URL = "https://painel.diretordiploma.com/page_privada/login.php"  # mantido só pra referência, não usado

# Rotas públicas (não exigem login) - mantidas pra compatibilidade
ROTAS_PUBLICAS = [
    "/static",
    "/aluno/static",
    "/favicon.ico",
    "/formatar_reconhecimento",
    "/certificados/validar",
    "/auth/logout",
    "/auth/logout_all",
    "/diplomas/public_pdf",
    "/aluno/diplomas/public_pdf",
    "/diplomas/api/data",
    "/aluno/diplomas/api/data",
]

# Todas as funções de autenticação viram no-op (não fazem nada)
def _get_bearer_token():
    return None

def _get_url_token():
    return None

def _validar_token_db(token: str):
    return None

def _renovar_expiracao(token: str, minutos: int = 30):
    pass

def _limpar_tokens_expirados():
    pass

def _revogar_token(token: str):
    pass

def _revogar_tokens_usuario(user_id: int):
    pass

def _redirect_login_and_clear_cookie():
    # Não redireciona mais - continua normal
    return None

def _strip_query_param(url: str, param: str) -> str:
    return url

INATIVIDADE_MIN = 30

def _flask_guard_inatividade(token: str) -> bool:
    return True  # sempre ativo - sem verificação

@app.after_request
def _renovar_cookie(resp):
    return resp  # não renova cookie, não faz nada

@app.before_request
def checar_sessao():
    """
    Filtro de autenticação REMOVIDO - libera TODAS as rotas
    """
    # Libera tudo: sem token, sem login, sem redirect
    return  # continua sem checar nada

# Rotas de logout mantidas, mas agora vazias (só redireciona pra raiz)
@app.get("/auth/logout")
def auth_logout():
    return redirect("/")  # só volta pra raiz, sem revogar nada

@app.get("/auth/logout_all")
def auth_logout_all():
    return redirect("/")  # só volta pra raiz, sem revogar nada

# =============================================================================
# Blueprint
# =============================================================================
bp = Blueprint('aluno', __name__, url_prefix='/aluno')



# === GRAU CONFERIDO — regras centralizadas (backend) =========================
import unicodedata, re

# Se True: sempre recalcula pelo backend (ignora valor salvo).
# Se False: só calcula quando o campo está vazio.
AUTO_OVERRIDE_GRAU = False

def _norm(s: str) -> str:
    s = (s or "").strip()
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s.lower()

def _sexo_f(sexo: str) -> str:
    # retorna 'F' para feminino; 'M' para demais
    n = _norm(sexo)
    return 'F' if n.startswith('fem') else 'M'

# Exceções profissionais (quando a IES outorga título profissional no diploma)
# regex do nome do curso -> (masc, fem) sem "em ..."
EXCECOES_PROFISSIONAIS = [
    (r"\bmedicina\b", ("Médico", "Médica")),
    (r"\bodontologia\b|\bdent[aá]ria\b", ("Cirurgião-Dentista", "Cirurgiã-Dentista")),
    (r"\bmedicina\b.*\bveterin[aá]ria\b|\bveterin[aá]ria\b", ("Médico Veterinário", "Médica Veterinária")),
    # Se sua prática institucional usar título profissional em Enfermagem:
    (r"\benfermagem\b", ("Enfermeiro", "Enfermeira")),
    # Exemplos para expandir (descomente se sua IES realmente usa no diploma):
    # (r"\bfarm[aá]cia\b", ("Farmacêutico", "Farmacêutica")),
    # (r"\barquitetura\b", ("Arquiteto e Urbanista", "Arquiteta e Urbanista")),
]

def _inferir_tipo_por_curso(curso_superior: str) -> str:
    n = _norm(curso_superior)
    if re.search(r"\blicenciatura\b", n): return "Licenciatura"
    if re.search(r"\btecnolog", n) or re.search(r"\btecnologia\b", n): return "Tecnológico"
    if re.search(r"\bbacharel", n): return "Bacharelado"
    return ""

def _aplicar_excecoes_profissionais(curso_superior: str, sexo: str) -> str:
    n = _norm(curso_superior)
    sx = _sexo_f(sexo)
    for pat, (m, f) in EXCECOES_PROFISSIONAIS:
        if re.search(pat, n):
            return f if sx == 'F' else m
    return ""

def _grau_padrao(tipo_curso: str, curso_superior: str, sexo: str) -> str:
    """
    Regra padrão (SEM 'em ...'):
      - Doutorado -> Doutor/Doutora
      - Mestrado  -> Mestre
      - Pós/Especialização -> Pós-graduado(a)
      - Licenciatura -> Licenciado(a)
      - Tecnólogo   -> Tecnólogo(a)
      - Bacharelado -> Bacharel
      - Sem tipo claro -> Graduado(a)
    """
    t  = _norm(tipo_curso)
    sx = _sexo_f(sexo)

    # Stricto sensu / Lato sensu
    if "doutor" in t or "doutorad" in t or "phd" in t:
        return "Doutora" if sx == 'F' else "Doutor"
    if "mestrad" in t or "mestre" in t:
        return "Mestre"
    if "pos" in t or "pós" in t or "lato sensu" in t or "especializa" in t:
        return "Pós-graduada" if sx == 'F' else "Pós-graduado"

    # Graduações
    if "licenc" in t:
        return "Licenciada" if sx == 'F' else "Licenciado"
    if "tecnolog" in t or "tecnologia" in t:
        return "Tecnóloga" if sx == 'F' else "Tecnólogo"
    if "bacharel" in t:
        return "Bacharel"

    # Sem tipo declarado → inferir pelo nome do curso (a inferência NÃO adiciona 'em ...')
    inf = _inferir_tipo_por_curso(curso_superior)
    if inf:
        # chama a si mesma com o tipo inferido, ignorando o nome do curso
        return _grau_padrao(inf, "", sexo)

    # Fallback
    return "Graduada" if sx == 'F' else "Graduado"

def determinar_grau(tipo_curso: str, curso_superior: str, sexo: str) -> str:
    """
    1) Exceções profissionais (Médico/Cirurgião-Dentista/Médico Veterinário/Enfermeiro …)
    2) Pós/mestrado/doutorado (sem 'em ...')
    3) Licenciatura/Tecnólogo/Bacharel (com 'em ...' quando fizer sentido)
    4) Fallback: Graduado/Graduada
    """
    exc = _aplicar_excecoes_profissionais(curso_superior, sexo)
    if exc:
        return exc
    return _grau_padrao(tipo_curso, curso_superior, sexo)

def aplicar_grau_automatico(conn, user_row: dict, details_row: dict) -> str:
    """
    Calcula e (se necessário) persiste users.grau_conferido.
    Retorna o valor final (calculado ou já existente).
    """
    grau_atual = (user_row.get("grau_conferido") or "").strip()
    tipo       = (user_row.get("tipo_curso") or "").strip() or (details_row.get("tipo_curso") or "").strip()
    curso      = (user_row.get("curso_superior") or "").strip() or (details_row.get("curso_superior") or "").strip()
    sexo       = (user_row.get("sexo") or "").strip() or (details_row.get("sexo") or "").strip()

    novo = determinar_grau(tipo, curso, sexo)

    if AUTO_OVERRIDE_GRAU or not grau_atual:
        if novo and novo != grau_atual:
            cur = conn.cursor()
            cur.execute("UPDATE users SET grau_conferido = %s WHERE id = %s", (novo, user_row["id"]))
            conn.commit()
            cur.close()
        return novo
    return grau_atual
# ===================================================================================================


# =============================================================================
# Utilidades
# =============================================================================
def gerar_codigo_unico(cursor, campo):
    while True:
        codigo = (
            random.randint(10000, 99999)
            if "registro" in campo
            else random.randint(100000000000, 999999999999)
        )
        cursor.execute(f"SELECT COUNT(*) as total FROM users WHERE {campo} = %s", (codigo,))
        total = cursor.fetchone()['total']
        if total == 0:
            return codigo

# ============================================================
# 🎓 DURAÇÃO DO CURSO (compartilhado entre matrícula e data de ingresso)
# ============================================================
DURACOES_ESPECIFICAS = {
    "medicina": 6,
    "medicina veterinaria": 5,
    "direito": 5,
    "psicologia": 5,
    "odontologia": 5,
    "arquitetura": 5,
    "farmacia": 5,
    "enfermagem": 5,
    "fisioterapia": 5,
    "nutricao": 4,
    "biomedicina": 4,
    "educacao fisica": 4,
    "administracao": 4,
    "contabilidade": 4,
    "ciencias contabeis": 4,
    "economia": 4,
    "geografia": 4,  # bacharel pode variar, mas padrão seguro
    "historia": 4,
}


def _normalizar_texto_curso(txt):
    import unicodedata
    txt = (txt or "").strip().lower()
    txt = unicodedata.normalize("NFD", txt)
    return "".join(c for c in txt if not unicodedata.combining(c))


def obter_duracao_curso(curso):
    curso = _normalizar_texto_curso(curso)

    # 🔥 engenharia (qualquer uma)
    if "engenharia" in curso:
        return 5

    # 🔥 tecnologia / tecnólogo
    if "tecnolog" in curso or "tecnologia" in curso:
        return 2

    # 🔥 licenciatura
    if "licenciatura" in curso:
        return 4

    # 🔥 cursos específicos
    for nome, anos in DURACOES_ESPECIFICAS.items():
        if nome in curso:
            return anos

    # 🔥 fallback inteligente
    if "bacharel" in curso:
        return 4

    return 4  # padrão geral seguro


def _ano_inicio_curso(user, user_details):
    """Ano em que o curso começou: ano de conclusão menos (duração - 1)."""
    data_conclusao = user_details.get("data_conclusao_superior")
    if not data_conclusao:
        return None
    try:
        data_conclusao = datetime.strptime(str(data_conclusao), "%Y-%m-%d")
    except Exception as e:
        print("[DATA_INGRESSO][ERRO DATA]:", e)
        return None

    curso = user.get("curso_superior") or ""
    anos = obter_duracao_curso(curso)
    return data_conclusao.year - (anos - 1)


# Gerar matrícula no formato AAAAMMXXXXXX (ano + mês + ID do usuário zero-padded)
def gerar_matricula(user_id, user, user_details):
    ano = _ano_inicio_curso(user, user_details)
    if ano is None:
        ano = datetime.now().year
    mes = "01"
    sequencial = str(user_id).zfill(6)
    return f"{ano}{mes}{sequencial}"


# Gera a data de ingresso do curso superior: janeiro do ano de início (mesma
# lógica da matrícula), no dia mais próximo do 20 que caia numa segunda-feira
# (nunca sábado/domingo, e sempre segunda quando possível).
def gerar_data_ingresso_superior(user, user_details):
    ano = _ano_inicio_curso(user, user_details)
    if ano is None:
        return None

    base = date(ano, 1, 20)
    dia_semana = base.weekday()  # segunda=0 ... domingo=6
    if dia_semana <= 3:
        ajustada = base - timedelta(days=dia_semana)
    else:
        ajustada = base + timedelta(days=(7 - dia_semana))
    return ajustada


# Função para criar e popular a tabela alunos_geral ================================================================================
def criar_e_sincronizar_alunos_geral():
    conn = conectar()
    cursor = conn.cursor(dictionary=True)

    # Pegar colunas atuais da tabela alunos_geral
    try:
        cursor.execute("SHOW COLUMNS FROM alunos_geral")
        colunas_geral = {col['Field'] for col in cursor.fetchall()}
    except mysql.connector.errors.ProgrammingError:
        colunas_geral = set()
        
    # Pegar colunas de origem
    cursor.execute("SHOW COLUMNS FROM users")
    cols_users = [col['Field'] for col in cursor.fetchall()]

    cursor.execute("SHOW COLUMNS FROM user_details")
    cols_details = [col['Field'] for col in cursor.fetchall()]

    # Remover colunas de ID e definir colunas finais
    ignorar_colunas = {'id', 'user_id', 'id_user', 'employee_id'}
    colunas = []
    vistos = set()
    for col in cols_users + cols_details:
        if col not in vistos and col not in ignorar_colunas:
            colunas.append(col)
            vistos.add(col)

    # Criar tabela alunos_geral se não existir
    if not colunas_geral:
        campos_sql = ",\n  ".join([f"`{col}` TEXT" for col in colunas])
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS alunos_geral (
                id INT AUTO_INCREMENT PRIMARY KEY,
                {campos_sql}
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
    else:
        # Adicionar colunas novas automaticamente
        novas_colunas = [col for col in colunas if col not in colunas_geral]
        for nova_coluna in novas_colunas:
            cursor.execute(f"ALTER TABLE alunos_geral ADD COLUMN `{nova_coluna}` TEXT")

    # Buscar registros e processar
    cursor.execute("SELECT * FROM users")
    todos_users = cursor.fetchall()
    cursor.fetchall()

    for user in todos_users:
        cursor.execute("SELECT * FROM user_details WHERE user_id = %s", (user['id'],))
        details = cursor.fetchone()
        cursor.fetchall()

        if not details:
            continue

        dados = {**user, **details}

        cpf = str(dados.get('cpf') or '').strip()
        curso = str(dados.get('curso_superior') or '').strip()
        inst = str(dados.get('instituicao') or '').strip()

        if not cpf or not curso or not inst:
            continue

        cursor.execute("""
            SELECT * FROM alunos_geral
            WHERE cpf = %s AND curso_superior = %s AND instituicao = %s
        """, (cpf, curso, inst))
        existente = cursor.fetchone()
        cursor.fetchall()

        if existente:
            precisa_atualizar = False
            for col in colunas:
                novo_valor = str(dados.get(col) or "").strip()
                antigo_valor = str(existente.get(col) or "").strip()
                if novo_valor and novo_valor != antigo_valor:
                    precisa_atualizar = True
                    break

            if precisa_atualizar:
                set_str = ", ".join([f"{k}=%s" for k in colunas])
                valores = [str(dados.get(k) or "") for k in colunas]
                valores.append(existente['id'])
                cursor.execute(f"UPDATE alunos_geral SET {set_str} WHERE id = %s", valores)
        else:
            campos = ", ".join(colunas)
            marcadores = ", ".join(["%s"] * len(colunas))
            valores = [str(dados.get(k) or "") for k in colunas]
            cursor.execute(f"INSERT INTO alunos_geral ({campos}) VALUES ({marcadores})", valores)

    conn.commit()
    cursor.close()
    conn.close()

# Vamos gerar códigos automaticamente =============================================================================
def gerar_dados_automaticos(data_conclusao_input):
    # Garante que a data seja um datetime completo
    if isinstance(data_conclusao_input, (datetime, date)):
        data_conclusao = datetime.combine(data_conclusao_input, datetime.min.time())
    else:
        data_conclusao = datetime.strptime(str(data_conclusao_input), "%Y-%m-%d")

    # Gera data de colação: +60 dias, mas sempre depois do dia 15 e em uma sexta-feira
    colacao = data_conclusao + timedelta(days=60)
    while colacao.weekday() != 4 or colacao.day <= 15:  # sexta-feira e depois do dia 15
        colacao += timedelta(days=1)

    # Gera data de registro: +5 dias úteis após colação
    dias_uteis = 0
    registro = colacao
    while dias_uteis < 5:
        registro += timedelta(days=1)
        if registro.weekday() < 5:  # dias úteis (segunda a sexta)
            dias_uteis += 1

    # Gera os números
    livro = str(random.randint(1, 99))                     # 1 ou 2 dígitos
    folha = f"{random.randint(0, 999):03d}"                # 3 dígitos
    sequencia = f"{random.randint(0, 9999999):07d}"        # 7 dígitos
    processo = f"{random.randint(0, 9999999):07d}"         # 7 dígitos

    return {
        "data_colacao": colacao.strftime("%Y-%m-%d"),
        "data_registro_diploma": registro.strftime("%Y-%m-%d"),
        "livro_registro": livro,
        "folha_diploma": folha,
        "sequencia_diploma": sequencia,
        "processo_diploma": processo
    }

# Definindo o diretório de upload e as extensões permitidas ========================================================
# Documentos permitidos
DOCUMENTOS = ['diploma', 'historico', 'declaracao_conclusao', 'certidao_colacao', 'xml']

# Base do script atual
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Caminho absoluto para a pasta de upload local: .../public_html/estacio/public/documentos
UPLOAD_LOCAL = os.path.abspath(os.path.join(BASE_DIR, '..', '..', 'public_html', 'public', 'documentos'))

# Alternativa para servidor VPS
UPLOAD_VPS = os.path.abspath("public/documentos")

# Usa o local se existir, senão usa o padrão VPS
UPLOAD_DIR = UPLOAD_LOCAL if os.path.exists(UPLOAD_LOCAL) else UPLOAD_VPS

# Criação automática de diretórios com permissão
os.makedirs(UPLOAD_DIR, exist_ok=True)


def doc_version(filename):
    """
    Timestamp de modificação de um documento gerado (histórico/diploma/declaração/
    certidão) em UPLOAD_DIR, pra usar como "?v=" no link "Ver Documento". O nginx
    serve /public/documentos/ com "expires 30d" — como o nome do arquivo não muda
    entre gerações (mesmo padrão "{numero_registro}_{doc}.pdf"), sem isso o
    navegador mostra a versão antiga em cache depois de regerar o mesmo documento.
    """
    if not filename:
        return 0
    try:
        return int(os.path.getmtime(os.path.join(UPLOAD_DIR, filename)))
    except OSError:
        return 0


app.jinja_env.globals['doc_version'] = doc_version

# Pasta de logs (relativa à pasta de upload)
LOG_DIR = os.path.abspath(os.path.join(UPLOAD_DIR, 'logs'))
os.makedirs(LOG_DIR, exist_ok=True)

# Caminho do Poppler (para conversão PDF → PNG)
if platform.system() == "Windows":
    POPPLER_PATH = os.path.abspath("poppler/24.08.0-0/bin/pdftoppm.exe")
else:
    POPPLER_PATH = "/usr/bin/pdftoppm"

if not os.path.isfile(POPPLER_PATH):
    raise Exception(f"Poppler não encontrado: {POPPLER_PATH}")

# Função para salvar logs da conversão
def salvar_logs_poppler(cmd, output, return_code):
    log_file = os.path.join(LOG_DIR, "conversao.log")
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(
            f"\n=== COMANDO ===\n{cmd}\n"
            f"\n=== SAÍDA ===\n{output}\n"
            f"=== RETORNO ===\n{return_code}\n{'='*60}\n"
        )


# Fazer upload de documento gerado automaticamente ==========================================================================
import shutil
from utils.pdf_proteger import proteger_pdf

def _ensure_user_and_get_registro(user_id: str):
    conn = conectar()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT numero_registro FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    cursor.close(); conn.close()
    if not user or not user.get("numero_registro"):
        raise ValueError("Número de registro não encontrado.")
    return user["numero_registro"]

def _pos_processar_pdf(doc: str, filepath: str, user_id: str, numero_registro: str):
    """
    Aplica a mesma lógica do /upload_documentos quando o arquivo já é um PDF salvo em `filepath`:
    - remove versões anteriores
    - converte PDF -> PNG -> WEBP
    - atualiza colunas no banco (campo ativo -> NULL, *_inativa = novo nome)
    """
    ext = "pdf"
    filename = os.path.basename(filepath)  # já deve vir com {numero_registro}_{doc}.pdf

    # Remove versões anteriores
    for f in os.listdir(UPLOAD_DIR):
        if f.startswith(f"{numero_registro}_{doc}."):
            try:
                os.remove(os.path.join(UPLOAD_DIR, f))
            except Exception:
                pass

    # Garante que está no lugar certo (se gerou em temp, move)
    destino = os.path.join(UPLOAD_DIR, filename)
    if os.path.abspath(filepath) != os.path.abspath(destino):
        shutil.move(filepath, destino)
    filepath = destino

    # Converter PDF -> PNG -> WEBP (igual à rota de upload)
    if ext == "pdf" and doc != "xml":
        output_base = os.path.join(UPLOAD_DIR, f"{numero_registro}_{doc}")
        cmd = f"\"{POPPLER_PATH}\" -png \"{filepath}\" \"{output_base}\""
        proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out, err = proc.communicate()
        salvar_logs_poppler(cmd, out.decode() + err.decode(), proc.returncode)
        if proc.returncode != 0:
            raise RuntimeError(f"Erro na conversão PDF → PNG ({doc})")

        page = 1
        any_image = False
        while True:
            png_path = f"{output_base}-{page}.png"
            webp_path = f"{output_base}_{page}.webp"
            if not os.path.exists(png_path):
                break
            any_image = True
            with Image.open(png_path) as img:
                img.save(webp_path, "webp", quality=80)
            os.remove(png_path)
            page += 1
        if not any_image:
            raise RuntimeError(f"Nenhuma imagem gerada ({doc})")

    # Atualiza banco (igual à rota de upload)
    conn = conectar()
    cursor = conn.cursor()
    cursor.execute(f"UPDATE users SET {doc} = NULL WHERE id = %s", (user_id,))
    cursor.execute(f"UPDATE users SET {doc}_inativa = %s WHERE id = %s", (filename, user_id))
    conn.commit()
    cursor.close(); conn.close()



# Rota para Upload de documentos =====================================================
@bp.route("/upload_documentos", methods=["POST"])
def upload_documentos():
    try:
        conn = conectar()
        cursor = conn.cursor(dictionary=True)

        user_id = request.form.get("user_id")
        if not user_id:
            return "ID do usuário não recebido.", 400

        cursor.execute("SELECT numero_registro, numero_registro_inativo FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        numero_registro = user and (user.get("numero_registro") or user.get("numero_registro_inativo"))
        if not numero_registro:
            return "Número de registro não encontrado.", 400

        os.makedirs(UPLOAD_DIR, exist_ok=True)

        for doc in DOCUMENTOS:
            file = request.files.get(doc)
            if file and file.filename:
                ext = file.filename.rsplit(".", 1)[-1].lower()
                filename = secure_filename(f"{numero_registro}_{doc}.{ext}")
                filepath = os.path.join(UPLOAD_DIR, filename)

                # Remove versões anteriores
                for f in os.listdir(UPLOAD_DIR):
                    if f.startswith(f"{numero_registro}_{doc}."):
                        try:
                            os.remove(os.path.join(UPLOAD_DIR, f))
                        except Exception:
                            continue

                file.save(filepath)
                if not os.path.exists(filepath):
                    return f"Erro ao salvar '{doc}'", 500

                # Se for PDF (exceto XML), proteger e converter em imagens
                if ext == "pdf" and doc != "xml":
                    # 🔒 Protege o PDF antes de converter
                    proteger_pdf(filepath)

                    output_base = os.path.join(UPLOAD_DIR, f"{numero_registro}_{doc}")
                    cmd = f"\"{POPPLER_PATH}\" -png \"{filepath}\" \"{output_base}\""
                    proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    out, err = proc.communicate()
                    salvar_logs_poppler(cmd, out.decode() + err.decode(), proc.returncode)

                    if proc.returncode != 0:
                        return f"Erro na conversão PDF → PNG ({doc})", 500

                    page = 1
                    while True:
                        png_path = f"{output_base}-{page}.png"
                        webp_path = f"{output_base}_{page}.webp"
                        if not os.path.exists(png_path):
                            if page == 1:
                                return f"Nenhuma imagem gerada ({doc})", 500
                            break
                        with Image.open(png_path) as img:
                            img.save(webp_path, "webp", quality=80)
                        os.remove(png_path)
                        page += 1

                # Atualização no banco
                if doc == "xml":
                    cursor.execute("UPDATE users SET diploma_xml = NULL WHERE id = %s", (user_id,))
                    cursor.execute("UPDATE users SET xml_inativa = %s WHERE id = %s", (filename, user_id))
                else:
                    cursor.execute(f"UPDATE users SET {doc} = NULL WHERE id = %s", (user_id,))
                    cursor.execute(f"UPDATE users SET {doc}_inativa = %s WHERE id = %s", (filename, user_id))

                conn.commit()

        cursor.close()
        conn.close()
        return "sucesso"

    except Exception as e:
        with open(os.path.join(LOG_DIR, "fatal.log"), "a", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        return "Erro interno", 500

# Alterar status de documentos de usuários =====================================================
@bp.route('/alterar_status_documento', methods=['POST'])
def alterar_status_documento():
    try:
        user_id = request.form.get('user_id')
        doc_type = request.form.get('documento')
        acao = request.form.get('acao')

        if not user_id or not doc_type or acao not in ['ativar', 'desativar']:
            return "Parâmetros inválidos", 400

        conn = conectar()
        cursor = conn.cursor()

        # Caso especial para XML
        if doc_type == 'xml':
            if acao == 'desativar':
                cursor.execute(
                    "UPDATE users SET xml_inativa = diploma_xml, diploma_xml = NULL WHERE id = %s", (user_id,)
                )
            elif acao == 'ativar':
                cursor.execute(
                    "UPDATE users SET diploma_xml = xml_inativa, xml_inativa = NULL WHERE id = %s", (user_id,)
                )
        else:
            # Regra padrão para documentos comuns
            if acao == 'desativar':
                cursor.execute(
                    f"UPDATE users SET {doc_type}_inativa = {doc_type}, {doc_type} = NULL WHERE id = %s", (user_id,)
                )
            elif acao == 'ativar':
                cursor.execute(
                    f"UPDATE users SET {doc_type} = {doc_type}_inativa, {doc_type}_inativa = NULL WHERE id = %s", (user_id,)
                )

        conn.commit()
        cursor.close()
        conn.close()
        return f"{acao.title()} realizado com sucesso"

    except Exception as e:
        import traceback
        print("Erro ao alterar status:", traceback.format_exc())
        return "Erro interno no servidor", 500

@bp.route("/editar", methods=["GET"])
def editar_usuario():
    user_id = request.args.get("id", type=int)
    if not user_id:
        return "Usuário não encontrado!"

    conn = conectar()
    cursor = conn.cursor(dictionary=True)

    # ============================================================
    # 🔄 Correção global ativo/inativo
    # ============================================================
    cursor.execute("""
        UPDATE users 
        SET 
            numero_registro = IF(status_diploma = 'ativo' AND (numero_registro IS NULL OR numero_registro = ''), numero_registro_inativo, numero_registro),
            codigo_consulta = IF(status_diploma = 'ativo' AND (codigo_consulta IS NULL OR codigo_consulta = ''), codigo_consulta_inativo, codigo_consulta),
            numero_registro_inativo = IF(status_diploma = 'inativo', IFNULL(numero_registro, numero_registro_inativo), NULL),
            codigo_consulta_inativo = IF(status_diploma = 'inativo', IFNULL(codigo_consulta, codigo_consulta_inativo), NULL),
            numero_registro = IF(status_diploma = 'inativo', NULL, numero_registro),
            codigo_consulta = IF(status_diploma = 'inativo', NULL, codigo_consulta)
        WHERE status_diploma IN ('ativo', 'inativo')
    """)
    conn.commit()

    # ============================================================
    # 🔢 Gerar códigos ausentes
    # ============================================================
    cursor.execute("""
        SELECT id, status_diploma FROM users WHERE 
        ((numero_registro IS NULL OR numero_registro = '') AND (numero_registro_inativo IS NULL OR numero_registro_inativo = '')) 
        OR 
        ((codigo_consulta IS NULL OR codigo_consulta = '') AND (codigo_consulta_inativo IS NULL OR codigo_consulta_inativo = ''))
    """)
    for row in cursor.fetchall():
        if row['status_diploma'] == 'ativo':
            cursor.execute(
                "UPDATE users SET numero_registro=%s, codigo_consulta=%s WHERE id=%s",
                (
                    gerar_codigo_unico(cursor, "numero_registro"),
                    gerar_codigo_unico(cursor, "codigo_consulta"),
                    row['id']
                )
            )
        else:
            cursor.execute(
                "UPDATE users SET numero_registro_inativo=%s, codigo_consulta_inativo=%s WHERE id=%s",
                (
                    gerar_codigo_unico(cursor, "numero_registro_inativo"),
                    gerar_codigo_unico(cursor, "codigo_consulta_inativo"),
                    row['id']
                )
            )
    conn.commit()

    # ============================================================
    # 📥 BUSCA ÚNICA (FONTE DE VERDADE)
    # ============================================================
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()

    cursor.execute("SELECT * FROM user_details WHERE user_id = %s", (user_id,))
    user_details = cursor.fetchone()

    if not user or not user_details:
        cursor.close()
        conn.close()
        return "Detalhes do usuário não encontrados."

    # ============================================================
    # 🎓 MATRÍCULA (AUTO CORREÇÃO)
    # ============================================================
    if not user.get("matricula"):
        nova_matricula = gerar_matricula(user["id"], user, user_details)

        user["matricula"] = nova_matricula

        cursor.execute(
            "UPDATE users SET matricula = %s WHERE id = %s",
            (nova_matricula, user_id)
        )
        conn.commit()

    # ============================================================
    # 🎓 DATA DE INGRESSO DO CURSO SUPERIOR (AUTO CORREÇÃO)
    # Mesma lógica de ano da matrícula (conclusão - duração do curso);
    # dia fixado na segunda-feira mais próxima do dia 20 de janeiro.
    # ============================================================
    if not user.get("data_ingresso_superior"):
        nova_data_ingresso = gerar_data_ingresso_superior(user, user_details)

        if nova_data_ingresso:
            user["data_ingresso_superior"] = nova_data_ingresso

            cursor.execute(
                "UPDATE users SET data_ingresso_superior = %s WHERE id = %s",
                (nova_data_ingresso, user_id)
            )
            conn.commit()

    # ============================================================
    # 📅 DADOS AUTOMÁTICOS
    # ============================================================
    if user.get("data_colacao") in [None, ""] or \
       user.get("data_registro_diploma") in [None, ""] or \
       user.get("livro_registro") in [None, ""] or \
       user.get("folha_diploma") in [None, ""] or \
       user.get("sequencia_diploma") in [None, ""] or \
       user.get("processo_diploma") in [None, ""]:

        data_conclusao = user_details.get("data_conclusao_superior")

        if data_conclusao:
            dados_auto = gerar_dados_automaticos(data_conclusao)

            for campo, valor in dados_auto.items():
                if user.get(campo) in [None, ""]:
                    user[campo] = valor
                    cursor.execute(
                        f"UPDATE users SET {campo} = %s WHERE id = %s",
                        (valor, user_id)
                    )

            conn.commit()

    # ============================================================
    # 🎓 GRAU AUTOMÁTICO
    # ============================================================
    try:
        grau_final = aplicar_grau_automatico(conn, user, user_details)
        if grau_final:
            user["grau_conferido"] = grau_final
    except Exception as e:
        print(f"[GRAU][warn] falha ao aplicar na edição: {e}")

    # ============================================================
    # 📚 DADOS AUXILIARES (SELECTS INDEPENDENTES OK)
    # ============================================================
    cursor.execute("SELECT * FROM instituicoes")
    instituicoes = cursor.fetchall()

    cursor.execute("""
        SELECT c.id AS curso_id, c.nome AS nome_curso, t.nome AS tipo_nome
        FROM cursos_estacio c
        JOIN tipos_curso t ON c.tipo_id = t.id
    """)
    cursos_raw = cursor.fetchall()

    cursos = [{
        'id': row['curso_id'],
        'nome_completo': f"{row['tipo_nome'].capitalize()} - {row['nome_curso']}"
    } for row in cursos_raw]

    cursor.execute("SELECT id, nome, sigla FROM estados_brasil")
    estados = cursor.fetchall()

    cursor.execute("SELECT id, nome, estado_id FROM cidades_brasil")
    cidades = cursor.fetchall()

    # ============================================================
    # 🌎 ESTADO / CIDADE DO USUÁRIO
    # ============================================================
    estado = {'estado_nome': '', 'estado_sigla': ''}

    if user_details.get("estado"):
        cursor.execute(
            "SELECT nome AS estado_nome, sigla AS estado_sigla FROM estados_brasil WHERE id = %s",
            (user_details['estado'],)
        )
        est = cursor.fetchone()
        if est:
            estado = est

    cidades_usuario = []
    if user_details.get("estado"):
        cursor.execute(
            "SELECT id, nome FROM cidades_brasil WHERE estado_id = %s ORDER BY nome",
            (user_details['estado'],)
        )
        cidades_usuario = cursor.fetchall()

    # ============================================================
    # 🔚 FINALIZA
    # ============================================================
    cursor.close()
    conn.close()

    return render_template(
        "editar.html",
        user=user,
        user_details=user_details,
        instituicoes=instituicoes,
        cursos=cursos,
        estados=estados,
        cidades=cidades,
        estado=estado,
        cidades_usuario=cidades_usuario,
        carga_horaria=user.get('carga_horaria', '')
    )

# Rota para Carregar Cidades =====================================================
@app.route("/carregar_cidades", methods=["POST"])
def carregar_cidades():
    try:
        estado_id = request.form.get("estado_id")
        if not estado_id:
            return jsonify([])

        conn = conectar()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, nome FROM cidades_brasil WHERE estado_id = %s ORDER BY nome", (estado_id,))
        cidades = cursor.fetchall()
        cursor.close()
        conn.close()

        return jsonify(cidades)

    except Exception as e:
        import traceback
        print("Erro ao carregar cidades:", traceback.format_exc())
        return jsonify([]), 500

# Rota para Adicionar Cidade Nova ================================================
@app.route("/adicionar_cidade", methods=["POST"])
def adicionar_cidade():
    try:
        nome = (request.form.get("nome") or "").strip()
        estado_id = request.form.get("estado_id")
        if not nome or not estado_id:
            return jsonify(success=False, message="Informe o nome da cidade e o estado."), 400

        conn = conectar()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT id, nome FROM cidades_brasil WHERE estado_id = %s AND nome = %s",
            (estado_id, nome)
        )
        existente = cursor.fetchone()
        if existente:
            cursor.close()
            conn.close()
            return jsonify(success=True, id=existente["id"], nome=existente["nome"], ja_existia=True)

        # cidades_brasil.estado_sigla é NOT NULL sem default — precisa vir de estados_brasil
        cursor.execute("SELECT sigla FROM estados_brasil WHERE id = %s", (estado_id,))
        est = cursor.fetchone()
        if not est:
            cursor.close()
            conn.close()
            return jsonify(success=False, message="Estado não encontrado."), 400

        cursor.execute(
            "INSERT INTO cidades_brasil (nome, estado_id, estado_sigla) VALUES (%s, %s, %s)",
            (nome, estado_id, est["sigla"])
        )
        conn.commit()
        novo_id = cursor.lastrowid
        cursor.close()
        conn.close()

        return jsonify(success=True, id=novo_id, nome=nome, ja_existia=False)

    except Exception as e:
        import traceback
        print("Erro ao adicionar cidade:", traceback.format_exc())
        return jsonify(success=False, message=str(e)), 500

# Função para salvar os detalhes do usuário =================================================
@bp.route("/salvar_detalhes", methods=["POST"])
def salvar_detalhes():
    try:
        user_id = request.form.get("user_id")
        if not user_id:
            return "ID do usuário não informado!", 400

        conn = conectar()
        cursor = conn.cursor(dictionary=True)

        # Descobre as colunas
        cursor.execute("SHOW COLUMNS FROM users")
        colunas_users = cursor.fetchall()

        cursor.execute("SHOW COLUMNS FROM user_details")
        colunas_details = cursor.fetchall()

        # Dados recebidos
        dados = request.form.to_dict()

        # Normaliza nome
        if "nome" in dados:
            dados["nome"] = (dados["nome"] or "").strip().upper()

        # Tipos numéricos do MySQL: string vazia ('') não é um inteiro/decimal
        # válido em modo estrito (erro 1366) — precisa virar NULL, não "".
        _TIPOS_NUMERICOS = ("tinyint", "smallint", "mediumint", "int", "bigint", "decimal", "float", "double")

        # ===== Função auxiliar para validar tamanho =====
        def validar_tamanho(colunas, dados):
            dados_filtrados = {}
            for col in colunas:
                campo = col["Field"]
                if campo == "id":
                    continue

                if campo in dados:
                    tipo = col["Type"]
                    valor_bruto = dados[campo]

                    if valor_bruto == "" and tipo.startswith(_TIPOS_NUMERICOS):
                        dados_filtrados[campo] = None
                        continue

                    valor = str(valor_bruto)

                    # Descobre tamanho máximo do campo
                    if "varchar" in tipo:
                        limite = int(tipo.split("(")[1].split(")")[0])
                        if len(valor) > limite:
                            raise ValueError(f"Campo '{campo}' excede {limite} caracteres")

                    dados_filtrados[campo] = valor
            return dados_filtrados

        # ===== Valida os dois conjuntos ANTES de escrever qualquer coisa no banco =====
        # (tudo ou nada: se validar_tamanho estourar em QUALQUER campo de QUALQUER uma
        # das duas tabelas, nenhuma UPDATE é executada. Antes, a validação e a escrita de
        # cada tabela aconteciam juntas em blocos separados — se a 2ª tabela falhasse
        # depois da 1ª já ter rodado seu UPDATE (sem commit ainda), o commit único no
        # final nunca era alcançado, e o UPDATE da 1ª tabela ficava pendurado até a
        # conexão fechar sozinha e reverter tudo — descartando silenciosamente até
        # campos válidos e sem relação nenhuma com o campo que de fato excedeu o limite.)
        try:
            dados_users = validar_tamanho(colunas_users, dados)
            dados_details = validar_tamanho(colunas_details, dados)
        except Exception as e:
            cursor.close()
            conn.close()
            print("ERRO DE VALIDAÇÃO AO SALVAR:", e)
            return str(e), 400

        try:
            if dados_users:
                campos = ", ".join(f"{k} = %s" for k in dados_users.keys())
                valores = list(dados_users.values())
                valores.append(user_id)

                query = f"UPDATE users SET {campos} WHERE id = %s"
                cursor.execute(query, valores)

            if dados_details:
                campos = ", ".join(f"{k} = %s" for k in dados_details.keys())
                valores = list(dados_details.values())
                valores.append(user_id)

                query = f"UPDATE user_details SET {campos} WHERE user_id = %s"
                cursor.execute(query, valores)

        except Exception as e:
            conn.rollback()
            cursor.close()
            conn.close()
            print("ERRO AO ATUALIZAR BANCO:", e)
            return str(e), 400

        # Confirma tudo
        conn.commit()

        # ===== Recalcular grau automaticamente =====
        try:
            cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
            u2 = cursor.fetchone()

            cursor.execute("SELECT * FROM user_details WHERE user_id = %s", (user_id,))
            d2 = cursor.fetchone()

            if u2 and d2:
                aplicar_grau_automatico(conn, u2, d2)

        except Exception as e:
            print("[GRAU][warn] Falha ao recalcular:", e)

        cursor.close()
        conn.close()

        return "Atualização realizada com sucesso!"

    except Exception:
        print(traceback.format_exc())
        return "Erro interno ao salvar dados.", 500

# Rota para gerar XML ===========================================================================================
@app.route("/aluno/gerar_xml", methods=["POST"])
def gerar_xml():
    import xml.etree.ElementTree as ET
    import uuid
    from datetime import datetime

    user_id = request.form.get("user_id")
    if not user_id:
        return "ID do usuário não informado", 400

    conn = conectar()
    cursor = conn.cursor(dictionary=True)

    # Buscar dados do usuário
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()

    cursor.execute("SELECT * FROM user_details WHERE user_id = %s", (user_id,))
    user_details = cursor.fetchone()

    if not user or not user_details:
        cursor.close()
        conn.close()
        return "Dados do usuário não encontrados", 404
    
    # Buscar nome e sigla do estado com base no ID
    estado_id = user.get("estado_nascimento")
    sigla_uf = ""
    nome_uf = ""

    if estado_id:
        cursor.execute("SELECT nome, sigla FROM estados_brasil WHERE id = %s", (estado_id,))
        estado_info = cursor.fetchone()
        if estado_info:
            nome_uf = estado_info["nome"]
            sigla_uf = estado_info["sigla"]

    # Validação de campos obrigatórios
    campos_obrigatorios = ['numero_registro', 'data_colacao', 'codigo_municipio', 'codigo_curso_emec', 'codigo_consulta']
    for campo in campos_obrigatorios:
        if not user.get(campo):
            cursor.close()
            conn.close()
            return f"Erro: Campo obrigatório '{campo}' está vazio ou ausente.", 400

    # Abrir o modelo XML
    modelo_path = os.path.abspath(os.path.join(BASE_DIR, 'modelo', 'modelo.xml'))
    if not os.path.exists(modelo_path):
        cursor.close()
        conn.close()
        return "Modelo XML não encontrado", 500

    tree = ET.parse(modelo_path)
    root = tree.getroot()
    NS = {'ns': 'http://portal.mec.gov.br/diplomadigital/arquivos-em-xsd'}
    ET.register_namespace('', NS['ns'])

    def ns(tag): return f".//ns:{tag}"
    def set_tag(path, valor):
        tag = root.find(path, namespaces=NS)
        if tag is not None and valor:
            tag.text = str(valor)

    # Geração automática do diploma_id
    try:
        ano = datetime.strptime(str(user['data_colacao']), "%Y-%m-%d").year + 1
    except:
        ano = datetime.now().year + 1
    diploma_id = f"{ano}{user['numero_registro']}"
    set_tag(ns('Diplomado/ns:ID'), diploma_id)

    # Código de validação
    set_tag(ns('DadosRegistro/ns:Seguranca/ns:CodigoValidacao'), user['codigo_consulta'])

    # Dados pessoais
    set_tag(ns('Diplomado/ns:Nome'), user['nome'])
    set_tag(ns('Diplomado/ns:CPF'), user['cpf'])
    set_tag(ns('Diplomado/ns:Sexo'), user['sexo'])
    set_tag(ns('Diplomado/ns:DataNascimento'), user['data_nascimento'])

    # RG: Número
    rg_numero = user.get('rg') or ''
    set_tag(ns('Diplomado/ns:RG/ns:Numero'), rg_numero)

    # RG: UF → extraída do orgao_expedidor (depois de - ou /)
    uf_rg = ""
    orgao = (user_details.get('orgao_expedidor') or '').strip().upper()

    if orgao and rg_numero:  # só tenta se tiver RG preenchido
        # Remove espaços extras e normaliza separadores
        orgao_limpo = orgao.replace(' ', '')  # remove todos os espaços

        # Tenta achar depois de '-' ou '/'
        separadores = ['-', '/']
        for sep in separadores:
            if sep in orgao_limpo:
                partes = orgao_limpo.split(sep)
                if len(partes) > 1:
                    uf_candidata = partes[-1].strip()  # pega a última parte
                    # Valida se é uma UF válida de 2 letras
                    if len(uf_candidata) == 2 and uf_candidata.isalpha():
                        uf_rg = uf_candidata
                        break

        # Fallback: se não achou com separador, tenta as últimas 2 letras (ex: SSPMG → MG)
        if not uf_rg and len(orgao_limpo) >= 2:
            uf_candidata = orgao_limpo[-2:]
            if uf_candidata.isalpha():
                uf_rg = uf_candidata

    # Se ainda não achou nada, opcional: usa a UF da naturalidade como fallback
    if not uf_rg:
        uf_rg = sigla_uf  # ou deixe "" se quiser forçar erro quando vazio

    set_tag(ns('Diplomado/ns:RG/ns:UF'), uf_rg)

    # Naturalidade ---------------------------------------------------
    
    naturalidade = (user.get("naturalidade") or "").strip()
    
    cidade_nascimento = ""
    uf_nascimento = sigla_uf
    
    if " - " in naturalidade:
        partes = naturalidade.split(" - ")
        cidade_nascimento = partes[0].strip()
        uf_extraida = partes[1].strip().upper()
    
        if len(uf_extraida) == 2:
            uf_nascimento = uf_extraida
    else:
        cidade_nascimento = naturalidade or "Não informado"

    set_tag(ns('Diplomado/ns:Naturalidade/ns:CodigoMunicipio'), user.get("codigo_municipio"))
    set_tag(ns('Diplomado/ns:Naturalidade/ns:UF'), uf_nascimento)
    set_tag(ns('Diplomado/ns:Naturalidade/ns:NomeMunicipio'), cidade_nascimento)

    # --------------------------------------------
    # GARANTIR GRAU CORRETO ANTES DE POPULAR O XML
    # --------------------------------------------
    try:
        grau_xml = aplicar_grau_automatico(conn, user, user_details)  # persiste se necessário
        user["grau_conferido"] = grau_xml
    except Exception as e:
        print(f"[GRAU][warn] falha ao aplicar no XML: {e}")

    # =========================
    # Curso
    # =========================
    set_tag(ns('DadosCurso/ns:NomeCurso'), user.get('curso_superior'))
    set_tag(ns('DadosCurso/ns:CodigoCursoEMEC'), user.get('codigo_curso_emec'))
    set_tag(ns('DadosCurso/ns:Modalidade'), user.get('modalidade_curso'))
    set_tag(ns('DadosCurso/ns:GrauConferido'), user.get('grau_conferido'))
    set_tag(ns('DadosCurso/ns:TituloConferido/ns:OutroTitulo'), user.get('titulo_conferido'))

    # =========================
    # Endereço do curso
    # =========================
    set_tag(ns('DadosCurso/ns:EnderecoCurso/ns:Logradouro'), user.get('endereco_universidade'))

    # <informacoes_mec> do <DadosCurso>
    inf_mec_tag = root.find(ns('DadosCurso/ns:informacoes_mec'), namespaces=NS)
    if inf_mec_tag is not None:
        # Remove qualquer conteúdo filho atual (inclusive Número/Data errados)
        for child in list(inf_mec_tag):
            inf_mec_tag.remove(child)

        # Cria apenas <Tipo> com o conteúdo vindo da coluna
        tipo_tag = ET.SubElement(inf_mec_tag, f"{{{NS['ns']}}}Tipo")
        tipo_tag.text = user.get('reconhecimento_mec') or ''

    # Conclusão
    set_tag(ns('DataConclusao'), user_details.get('data_conclusao_superior'))

    # Registro do diploma
    set_tag(ns('LivroRegistro/ns:LivroRegistro'), user.get('livro_registro'))
    set_tag(ns('LivroRegistro/ns:NumeroFolhaDoDiploma'), user.get('folha_diploma'))
    set_tag(ns('LivroRegistro/ns:NumeroSequenciaDoDiploma'), user.get('sequencia_diploma'))
    set_tag(ns('LivroRegistro/ns:ProcessoDoDiploma'), user.get('processo_diploma'))
    data_registro = user.get('data_registro_diploma')

    data_registro = user.get('data_registro_diploma')

    if isinstance(data_registro, datetime):
        data_registro = data_registro.strftime("%Y-%m-%d")

    set_tag(ns('LivroRegistro/ns:DataRegistroDiploma'), data_registro)
    set_tag(ns('LivroRegistro/ns:DataExpedicaoDiploma'), data_registro)

    set_tag(ns('LivroRegistro/ns:DataColacaoGrau'), user.get('data_colacao'))
    set_tag(ns('LivroRegistro/ns:ResponsavelRegistro/ns:Nome'), user.get('responsavel_nome'))
    set_tag(ns('LivroRegistro/ns:ResponsavelRegistro/ns:CPF'), user.get('responsavel_cpf'))

    # IES emissora
    set_tag(ns('IesEmissora/ns:Nome'), user.get('instituicao'))
    set_tag(ns('IesEmissora/ns:CodigoMEC'), user.get('ies_codigo_mec'))
    set_tag(ns('IesEmissora/ns:CNPJ'), user.get('ies_cnpj'))
    set_tag(ns('IesEmissora/ns:Endereco/ns:Logradouro'), user.get('endereco_universidade'))
    # Alterar o nome do reitor dentro do XML assinado
    x509_tag = root.find(".//{http://www.w3.org/2000/09/xmldsig#}X509SubjectName")
    if x509_tag is not None and user.get("reitor"):
        valor_original = x509_tag.text
        partes = valor_original.split(',')
        for i, parte in enumerate(partes):
            if parte.strip().startswith("CN="):
                partes[i] = f"CN={user.get('reitor')}"
                break
        x509_tag.text = ",".join(partes)

    # Gerar e salvar XML
    xml_filename = f"{user['numero_registro']}_documento.xml"
    caminho_final = os.path.join(UPLOAD_DIR, xml_filename)
    tree.write(caminho_final, encoding='utf-8', xml_declaration=True)

    # Atualiza banco
    conn = conectar()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET diploma_id = %s, diploma_xml = NULL, xml_inativa = %s WHERE id = %s", (diploma_id, xml_filename, user_id))
    conn.commit()
    cursor.close()
    conn.close()

    return "XML gerado com sucesso!"

# Rota para download de XML =======================================================================================
@app.route('/aluno/download_xml/<int:user_id>')
def download_xml(user_id):
    inativa = request.args.get('inativa') == '1'
    conn = conectar()  # sua função de conexão
    cursor = conn.cursor(dictionary=True)
    try:
        if inativa:
            cursor.execute("SELECT xml_inativa FROM users WHERE id = %s", (user_id,))
            row = cursor.fetchone()
            filename = row['xml_inativa'] if row else None
        else:
            cursor.execute("SELECT diploma_xml FROM users WHERE id = %s", (user_id,))
            row = cursor.fetchone()
            filename = row['diploma_xml'] if row else None
        
        if not filename:
            return "XML não encontrado", 404
        
        caminho = os.path.join(UPLOAD_DIR, filename)  # ajuste UPLOAD_DIR pro seu
        if not os.path.exists(caminho):
            return "Arquivo não encontrado no servidor", 404
        
        return send_file(
            caminho,
            mimetype='application/xml',
            as_attachment=True,
            download_name=filename
        )
    finally:
        cursor.close()
        conn.close()


# Formatação de reconhecimento MEC ====================================================================
@app.route("/formatar_reconhecimento", methods=["POST"])
def formatar_reconhecimento():
    data = request.get_json()
    texto = data.get("texto", "")

    # Linhas de entrada tratadas
    linhas = texto.strip().splitlines()
    resultado = []

    for linha in linhas:
        # Remove termos indesejados
        linha = linha.replace("Vinculado ao Ciclo Avaliativo", "")
        linha = linha.replace("Anterior", "")
        linha = linha.replace("Proximo", "")
        linha = linha.strip()

        if not linha:
            continue

        partes = linha.split("\t")
        partes = [p.strip() for p in partes if p.strip()]

        if len(partes) >= 5:
            tipo = partes[0]
            ato = partes[1]
            numero = partes[2]
            data_ato = partes[3]
            data_dou = partes[-1]  # última data como DOU

            frase = f"{tipo} pela {ato} nº {numero} de {data_ato}"
            resultado.append(frase)
            resultado.append(f"DOU: {data_dou}")
        elif len(partes) >= 4:
            tipo = partes[0]
            ato = partes[1]
            numero = partes[2]
            data_ato = partes[3]
            resultado.append(f"{tipo} pela {ato} nº {numero} de {data_ato}")
        else:
            resultado.append(" ".join(partes))

    return jsonify({"formatado": "\n".join(resultado)})

app.register_blueprint(bp)

@app.get("/__debug/routes")
def _debug_routes():
    lines = []
    for rule in app.url_map.iter_rules():
        methods = ", ".join(sorted(m for m in rule.methods if m not in {"HEAD", "OPTIONS"}))
        lines.append(f"{rule.rule}  ->  {methods}  (endpoint={rule.endpoint})")
    return "<pre>" + "\n".join(sorted(lines)) + "</pre>"

# Obs.: os estáticos em /aluno/static/... já são servidos pelo blueprint
# `aluno_static_bp` importado de routes.diplomas. Não recrie o blueprint aqui.

# Porta padrão do Flask
if __name__ == "__main__":
    criar_e_sincronizar_alunos_geral()
    app.run(host='0.0.0.0', port=5252)
