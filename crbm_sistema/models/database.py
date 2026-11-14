"""
Modelos do banco de dados — prefixo CRBM_
Tabelas criadas automaticamente via db.create_all()
"""

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import enum, secrets, uuid

db = SQLAlchemy()

# ── Fuso horário de Brasília ─────────────────────────────────────────────────
_TZ_BRASILIA = ZoneInfo("America/Sao_Paulo")

def agora_brasilia() -> datetime:
    """Retorna o datetime atual no horário de Brasília (naive, compatível com SQLite/SQLAlchemy)."""
    return datetime.now(_TZ_BRASILIA).replace(tzinfo=None)


# ── Enums ────────────────────────────────────────────────────────────────────

class TipoPessoa(enum.Enum):
    FISICA   = "PF"
    JURIDICA = "PJ"

class StatusRegistro(enum.Enum):
    PENDENTE  = "PENDENTE"
    ATIVO     = "ATIVO"
    INATIVO   = "INATIVO"
    SUSPENSO  = "SUSPENSO"
    CANCELADO = "CANCELADO"


# ── CRBM_categorias ──────────────────────────────────────────────────────────

class CRBM_Categorias(db.Model):
    """Categorias profissionais do conselho."""
    __tablename__ = "CRBM_categorias"

    id           = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nome         = db.Column(db.String(120), nullable=False)
    descricao    = db.Column(db.Text)
    tipo_pessoa  = db.Column(db.Enum(TipoPessoa), nullable=False, default=TipoPessoa.FISICA)
    ativo        = db.Column(db.Boolean, default=True, nullable=False)
    data_criacao = db.Column(db.DateTime, default=agora_brasilia, nullable=False)

    profissionais = db.relationship("CRBM_Profissionais", backref="categoria", lazy="dynamic")
    empresas      = db.relationship("CRBM_Empresas",      backref="categoria", lazy="dynamic")

    def __repr__(self):
        return f"<Categoria {self.nome}>"


# ── CRBM_usuarios ─────────────────────────────────────────────────────────────

class CRBM_Usuarios(db.Model):
    """Usuários do sistema (profissionais e empresas)."""
    __tablename__ = "CRBM_usuarios"

    id                 = db.Column(db.Integer,      primary_key=True, autoincrement=True)
    cpf_cnpj           = db.Column(db.String(18),   unique=True, nullable=False, index=True)
    email              = db.Column(db.String(180),  unique=True, nullable=False, index=True)
    senha_hash         = db.Column(db.String(256),  nullable=False)
    nome               = db.Column(db.String(180),  nullable=False)
    tipo_pessoa        = db.Column(db.Enum(TipoPessoa), nullable=False, default=TipoPessoa.FISICA)
    telefone           = db.Column(db.String(20))
    ativo              = db.Column(db.Boolean, default=True, nullable=False)
    email_verificado   = db.Column(db.Boolean, default=False, nullable=False)
    data_criacao       = db.Column(db.DateTime, default=agora_brasilia, nullable=False)
    data_atualizacao   = db.Column(db.DateTime, default=agora_brasilia, onupdate=agora_brasilia)
    ultimo_acesso      = db.Column(db.DateTime)

    profissional  = db.relationship("CRBM_Profissionais",   backref="usuario", uselist=False)
    empresa       = db.relationship("CRBM_Empresas",        backref="usuario", uselist=False)
    tentativas    = db.relationship("CRBM_TentativasLogin", backref="usuario", lazy="dynamic")
    recuperacoes  = db.relationship("CRBM_RecuperacaoSenha",backref="usuario", lazy="dynamic")

    def set_senha(self, senha: str):
        self.senha_hash = generate_password_hash(senha)

    def check_senha(self, senha: str) -> bool:
        return check_password_hash(self.senha_hash, senha)

    def __repr__(self):
        return f"<Usuario {self.cpf_cnpj}>"


# ── CRBM_profissionais ───────────────────────────────────────────────────────

class CRBM_Profissionais(db.Model):
    """Dados profissionais vinculados a um usuário."""
    __tablename__ = "CRBM_profissionais"

    id               = db.Column(db.Integer,     primary_key=True, autoincrement=True)
    usuario_id       = db.Column(db.Integer,     db.ForeignKey("CRBM_usuarios.id"),   nullable=False)
    categoria_id     = db.Column(db.Integer,     db.ForeignKey("CRBM_categorias.id"), nullable=True)
    numero_registro  = db.Column(db.String(50),  unique=True)
    especialidade    = db.Column(db.String(150))
    status           = db.Column(db.Enum(StatusRegistro), default=StatusRegistro.PENDENTE, nullable=False)
    data_inscricao   = db.Column(db.DateTime)
    data_criacao     = db.Column(db.DateTime, default=agora_brasilia, nullable=False)
    data_atualizacao = db.Column(db.DateTime, default=agora_brasilia, onupdate=agora_brasilia)

    def __repr__(self):
        return f"<Profissional {self.numero_registro}>"


# ── CRBM_empresas ────────────────────────────────────────────────────────────

class CRBM_Empresas(db.Model):
    """Dados de empresa vinculados a um usuário."""
    __tablename__ = "CRBM_empresas"

    id               = db.Column(db.Integer,    primary_key=True, autoincrement=True)
    usuario_id       = db.Column(db.Integer,    db.ForeignKey("CRBM_usuarios.id"),   nullable=False)
    categoria_id     = db.Column(db.Integer,    db.ForeignKey("CRBM_categorias.id"), nullable=True)
    razao_social     = db.Column(db.String(200),nullable=False)
    cnpj             = db.Column(db.String(18), unique=True, nullable=False)
    numero_registro  = db.Column(db.String(50), unique=True)
    status           = db.Column(db.Enum(StatusRegistro), default=StatusRegistro.PENDENTE, nullable=False)
    data_inscricao   = db.Column(db.DateTime)
    data_criacao     = db.Column(db.DateTime, default=agora_brasilia, nullable=False)
    data_atualizacao = db.Column(db.DateTime, default=agora_brasilia, onupdate=agora_brasilia)

    def __repr__(self):
        return f"<Empresa {self.razao_social}>"


# ── CRBM_tentativas_login ────────────────────────────────────────────────────

class CRBM_TentativasLogin(db.Model):
    """Registro de todas as tentativas de login (auditoria)."""
    __tablename__ = "CRBM_tentativas_login"

    id             = db.Column(db.Integer,   primary_key=True, autoincrement=True)
    usuario_id     = db.Column(db.Integer,   db.ForeignKey("CRBM_usuarios.id"), nullable=True)
    cpf_cnpj       = db.Column(db.String(18))
    ip_address     = db.Column(db.String(45))
    user_agent     = db.Column(db.String(300))
    sucesso        = db.Column(db.Boolean,   default=False, nullable=False)
    data_tentativa = db.Column(db.DateTime,  default=agora_brasilia, nullable=False)

    def __repr__(self):
        return f"<Tentativa {self.cpf_cnpj} {'OK' if self.sucesso else 'FAIL'}>"


# ── CRBM_recuperacao_senha ───────────────────────────────────────────────────

class CRBM_RecuperacaoSenha(db.Model):
    """Tokens para recuperação de senha via e-mail."""
    __tablename__ = "CRBM_recuperacao_senha"

    id               = db.Column(db.Integer,    primary_key=True, autoincrement=True)
    usuario_id       = db.Column(db.Integer,    db.ForeignKey("CRBM_usuarios.id"), nullable=False)
    token            = db.Column(db.String(100),unique=True, nullable=False, default=lambda: secrets.token_urlsafe(48))
    data_criacao     = db.Column(db.DateTime,   default=agora_brasilia, nullable=False)
    data_expiracao   = db.Column(db.DateTime,   nullable=False, default=lambda: agora_brasilia() + timedelta(hours=24))
    usado            = db.Column(db.Boolean,    default=False, nullable=False)

    def is_valido(self) -> bool:
        return not self.usado and agora_brasilia() < self.data_expiracao

    def __repr__(self):
        return f"<RecuperacaoSenha usuario={self.usuario_id}>"


# ── CRBM_sessoes ─────────────────────────────────────────────────────────────

class CRBM_Sessoes(db.Model):
    """Sessões ativas dos usuários (controle de acesso)."""
    __tablename__ = "CRBM_sessoes"

    id            = db.Column(db.Integer,    primary_key=True, autoincrement=True)
    usuario_id    = db.Column(db.Integer,    db.ForeignKey("CRBM_usuarios.id"), nullable=False)
    token_sessao  = db.Column(db.String(100),unique=True, nullable=False, default=lambda: secrets.token_urlsafe(48))
    ip_address    = db.Column(db.String(45))
    user_agent    = db.Column(db.String(300))
    data_criacao  = db.Column(db.DateTime,   default=agora_brasilia, nullable=False)
    data_expiracao= db.Column(db.DateTime,   nullable=False, default=lambda: agora_brasilia() + timedelta(hours=8))
    ativa         = db.Column(db.Boolean,    default=True, nullable=False)

    usuario = db.relationship("CRBM_Usuarios", backref=db.backref("sessoes", lazy="dynamic"))

    def __repr__(self):
        return f"<Sessao usuario={self.usuario_id}>"


# ── CRBM_logs_sistema ────────────────────────────────────────────────────────

class CRBM_LogsSistema(db.Model):
    """Log de ações relevantes no sistema."""
    __tablename__ = "CRBM_logs_sistema"

    id           = db.Column(db.Integer,   primary_key=True, autoincrement=True)
    usuario_id   = db.Column(db.Integer,   db.ForeignKey("CRBM_usuarios.id"), nullable=True)
    acao         = db.Column(db.String(100), nullable=False)
    descricao    = db.Column(db.Text)
    ip_address   = db.Column(db.String(45))
    data_acao    = db.Column(db.DateTime,  default=agora_brasilia, nullable=False)

    usuario = db.relationship("CRBM_Usuarios", backref=db.backref("logs", lazy="dynamic"))

    def __repr__(self):
        return f"<Log {self.acao} usuario={self.usuario_id}>"


# ── CRBM_documentos ──────────────────────────────────────────────────────────

class CRBM_Documentos(db.Model):
    """Documentos emitidos pelo conselho com código de autenticidade."""
    __tablename__ = "CRBM_documentos"

    id                   = db.Column(db.Integer,     primary_key=True, autoincrement=True)
    codigo_autenticidade = db.Column(db.String(100), unique=True, nullable=False, index=True)
    tipo_documento       = db.Column(db.String(150), nullable=False)
    titular_nome         = db.Column(db.String(200), nullable=False)
    titular_cpf_cnpj     = db.Column(db.String(18))
    numero_registro      = db.Column(db.String(50))
    data_emissao         = db.Column(db.DateTime,    nullable=False, default=agora_brasilia)
    data_validade        = db.Column(db.DateTime)
    ativo                = db.Column(db.Boolean,     default=True, nullable=False)
    observacoes          = db.Column(db.Text)
    data_criacao         = db.Column(db.DateTime,    default=agora_brasilia, nullable=False)

    def is_valido(self) -> bool:
        if not self.ativo:
            return False
        if self.data_validade and agora_brasilia() > self.data_validade:
            return False
        return True

    def __repr__(self):
        return f"<Documento {self.codigo_autenticidade}>"


# ── CRBM_denuncias ───────────────────────────────────────────────────────────

class CRBM_Denuncias(db.Model):
    """Registro de denúncias identificadas ao conselho."""
    __tablename__ = "CRBM_denuncias"

    id                = db.Column(db.Integer,     primary_key=True, autoincrement=True)
    protocolo         = db.Column(db.String(30),  unique=True, nullable=False, index=True)
    # Denunciante
    nome_denunciante  = db.Column(db.String(200), nullable=False)
    cpf_denunciante   = db.Column(db.String(18),  nullable=False)
    email_denunciante = db.Column(db.String(180), nullable=False)
    endereco          = db.Column(db.String(300))
    telefone_celular  = db.Column(db.String(20))
    telefone_fixo     = db.Column(db.String(20))
    # Denunciado
    nome_denunciado   = db.Column(db.String(200), nullable=False)
    tipo_denunciado   = db.Column(db.String(30),  default="profissional")  # profissional | empresa
    registro_denunciado = db.Column(db.String(60))
    # Denúncia
    descricao         = db.Column(db.Text,        nullable=False)
    # Controle
    status            = db.Column(db.String(30),  default="RECEBIDA", nullable=False)
    ip_address        = db.Column(db.String(45))
    data_criacao      = db.Column(db.DateTime,    default=agora_brasilia, nullable=False)

    def __repr__(self):
        return f"<Denuncia {self.protocolo}>"


# ── CRBM_pre_cadastros ───────────────────────────────────────────────────────

class StatusPreCadastro(enum.Enum):
    EM_ANDAMENTO = "EM_ANDAMENTO"
    ENVIADO      = "ENVIADO"
    EM_ANALISE   = "EM_ANALISE"
    APROVADO     = "APROVADO"
    REJEITADO    = "REJEITADO"


class CRBM_PreCadastro(db.Model):
    """
    Pré-cadastro de profissional (Biomédico/Técnico/Tecnólogo).
    Persistência progressiva: salvo a cada passo, identificado pelo CPF.
    """
    __tablename__ = "CRBM_pre_cadastros"

    id               = db.Column(db.String(36),  primary_key=True,
                                  default=lambda: str(uuid.uuid4()))

    # Identificação primária (CPF sem máscara)
    cpf              = db.Column(db.String(11),  unique=True, nullable=False, index=True)
    categoria        = db.Column(db.String(60),  default="BIOMÉDICO")

    # Campos-chave denormalizados para buscas rápidas
    nome             = db.Column(db.String(200))
    email            = db.Column(db.String(180))
    tipo_inscricao   = db.Column(db.String(80))

    # Controle de progresso
    passo_atual      = db.Column(db.Integer, default=2, nullable=False)
    status           = db.Column(db.Enum(StatusPreCadastro),
                                  default=StatusPreCadastro.EM_ANDAMENTO,
                                  nullable=False)
    protocolo        = db.Column(db.String(30), unique=True, nullable=True)

    # Dados de cada passo (JSON serializado)
    dados_p2         = db.Column(db.Text)   # Inscrição e identificação
    dados_p3         = db.Column(db.Text)   # Dados pessoais
    dados_p4         = db.Column(db.Text)   # Contato
    dados_p5         = db.Column(db.Text)   # Formação acadêmica
    dados_p6         = db.Column(db.Text)   # Nomes/qtd de arquivos (sem binário)

    # Senha criada no passo 7
    senha_hash       = db.Column(db.String(256))

    # Foto de perfil (nome do arquivo salvo em static/uploads/profile/)
    foto_perfil      = db.Column(db.String(200))

    # Auditoria
    ip_criacao       = db.Column(db.String(45))
    data_criacao     = db.Column(db.DateTime, default=agora_brasilia, nullable=False)
    data_atualizacao = db.Column(db.DateTime, default=agora_brasilia,
                                  onupdate=agora_brasilia)

    def set_senha(self, senha: str):
        self.senha_hash = generate_password_hash(senha)

    def check_senha(self, senha: str) -> bool:
        return check_password_hash(self.senha_hash, senha) if self.senha_hash else False

    def gerar_protocolo(self) -> str:
        self.protocolo = "PC-" + secrets.token_hex(5).upper()
        return self.protocolo

    def dados_por_passo(self, passo: int) -> dict:
        """Retorna o dict JSON do passo solicitado (ou {})."""
        import json
        mapa = {2: self.dados_p2, 3: self.dados_p3,
                4: self.dados_p4, 5: self.dados_p5, 6: self.dados_p6}
        raw = mapa.get(passo)
        try:
            return json.loads(raw) if raw else {}
        except Exception:
            return {}

    def salvar_passo(self, passo: int, form_data: dict):
        """Persiste os dados de um passo específico."""
        import json
        mapa = {2: "dados_p2", 3: "dados_p3",
                4: "dados_p4", 5: "dados_p5", 6: "dados_p6"}
        campo = mapa.get(passo)
        if campo:
            setattr(self, campo, json.dumps(form_data, ensure_ascii=False))
        # Sincroniza campos-chave
        if passo == 2:
            self.nome          = form_data.get("nome", self.nome)
            self.tipo_inscricao = form_data.get("tipo_inscricao", self.tipo_inscricao)
        if passo == 4:
            self.email = form_data.get("email", self.email)
        # Avança passo_atual somente se maior
        atual = self.passo_atual or 2
        if passo > atual:
            self.passo_atual = passo

    # ── Label legível para tipo_inscricao ────────────────────────────────────
    _TIPO_LABELS = {
        "definitivo_principal":   "Definitivo — Principal",
        "definitivo_suplementar": "Definitivo — Suplementar",
        "provisorio_principal":   "Provisório — Principal",
        "provisorio_suplementar": "Provisório — Suplementar",
    }

    @property
    def tipo_inscricao_label(self) -> str:
        """Retorna nome legível do tipo de inscrição (ex: 'Definitivo — Principal')."""
        raw = (self.tipo_inscricao or "").strip()
        return self._TIPO_LABELS.get(raw, raw.replace("_", " ").title() if raw else "—")

    def __repr__(self):
        return f"<PreCadastro CPF={self.cpf} passo={self.passo_atual} status={self.status.value}>"

    # Relacionamento com notificações
    notificacoes = db.relationship(
        "CRBM_Notificacao",
        backref="pre_cadastro",
        lazy="dynamic",
        order_by="CRBM_Notificacao.data_envio.desc()"
    )


# ── CRBM_notificacoes_pre_cadastro ───────────────────────────────────────────

class TipoNotificacao(enum.Enum):
    INFO    = "INFO"     # informação geral
    ALERTA  = "ALERTA"   # atenção / pendência
    MOTIVO  = "MOTIVO"   # motivo de indeferimento / exigência
    RETORNO = "RETORNO"  # retorno positivo / deferimento


class CRBM_Notificacao(db.Model):
    """
    Notificações enviadas pelo administrador ao solicitante de pré-cadastro.
    Exibidas na página de acompanhamento de status.
    """
    __tablename__ = "CRBM_notificacoes_pre_cadastro"

    id              = db.Column(db.Integer,    primary_key=True, autoincrement=True)
    pre_cadastro_id = db.Column(db.String(36), db.ForeignKey("CRBM_pre_cadastros.id"),
                                nullable=False, index=True)
    tipo            = db.Column(db.Enum(TipoNotificacao),
                                default=TipoNotificacao.INFO, nullable=False)
    mensagem        = db.Column(db.Text, nullable=False)
    enviado_por     = db.Column(db.String(120))   # nome/usuário do admin
    data_envio      = db.Column(db.DateTime, default=agora_brasilia, nullable=False)
    lido            = db.Column(db.Boolean,  default=False, nullable=False)

    def __repr__(self):
        return f"<Notificacao {self.tipo.value} pre_cadastro={self.pre_cadastro_id}>"


# ── CRBM_config_sistema ──────────────────────────────────────────────────────

class CRBM_ConfigSistema(db.Model):
    """Configurações em tempo real do sistema (chave/valor)."""
    __tablename__ = "CRBM_config_sistema"

    id    = db.Column(db.Integer,   primary_key=True, autoincrement=True)
    chave = db.Column(db.String(100), unique=True, nullable=False, index=True)
    valor = db.Column(db.Text)

    @staticmethod
    def get(chave: str, padrao=None):
        rec = CRBM_ConfigSistema.query.filter_by(chave=chave).first()
        return rec.valor if rec else padrao

    @staticmethod
    def set(chave: str, valor):
        rec = CRBM_ConfigSistema.query.filter_by(chave=chave).first()
        if rec:
            rec.valor = str(valor)
        else:
            rec = CRBM_ConfigSistema(chave=chave, valor=str(valor))
            db.session.add(rec)
        db.session.commit()

    def __repr__(self):
        return f"<Config {self.chave}={self.valor}>"


# ── CRBM_acessos_log ──────────────────────────────────────────────────────────

class CRBM_AcessoLog(db.Model):
    """Registro de todas as requisições recebidas (para análise e bloqueio)."""
    __tablename__ = "CRBM_acessos_log"

    id         = db.Column(db.Integer,  primary_key=True, autoincrement=True)
    ip         = db.Column(db.String(45),  nullable=False, index=True)
    user_agent = db.Column(db.String(500))
    path       = db.Column(db.String(400))
    metodo     = db.Column(db.String(10))
    is_bot     = db.Column(db.Boolean,  default=False, nullable=False)
    bloqueado  = db.Column(db.Boolean,  default=False, nullable=False)
    # Geolocalização (preenchida de forma assíncrona pelo painel)
    pais       = db.Column(db.String(80))
    regiao     = db.Column(db.String(80))
    cidade     = db.Column(db.String(80))
    isp        = db.Column(db.String(200))
    geo_ok     = db.Column(db.Boolean,  default=False)
    data       = db.Column(db.DateTime, default=agora_brasilia, nullable=False, index=True)

    def __repr__(self):
        return f"<AcessoLog ip={self.ip} bot={self.is_bot} bloq={self.bloqueado}>"


# ── CRBM_ip_whitelist ─────────────────────────────────────────────────────────

class CRBM_IPWhitelist(db.Model):
    """IPs liberados mesmo quando bloqueio geral está ativo."""
    __tablename__ = "CRBM_ip_whitelist"

    id              = db.Column(db.Integer,    primary_key=True, autoincrement=True)
    ip              = db.Column(db.String(45), unique=True, nullable=False, index=True)
    descricao       = db.Column(db.String(200))
    adicionado_por  = db.Column(db.String(120))
    data_adicao     = db.Column(db.DateTime,   default=agora_brasilia, nullable=False)

    def __repr__(self):
        return f"<Whitelist {self.ip}>"


# ── Seed de dados iniciais ───────────────────────────────────────────────────

def seed_database():
    """Popula dados iniciais apenas se as tabelas estiverem vazias."""
    if CRBM_Categorias.query.count() == 0:
        categorias = [
            # Pessoa Física
            CRBM_Categorias(nome="Biomédico",             descricao="Profissional graduado em Biomedicina",               tipo_pessoa=TipoPessoa.FISICA),
            CRBM_Categorias(nome="Técnico",               descricao="Técnico em Biomedicina",                             tipo_pessoa=TipoPessoa.FISICA),
            CRBM_Categorias(nome="Tecnólogo",             descricao="Tecnólogo em Biomedicina",                           tipo_pessoa=TipoPessoa.FISICA),
            # Pessoa Jurídica
            CRBM_Categorias(nome="Empresa",               descricao="Empresa de serviços biomédicos",                     tipo_pessoa=TipoPessoa.JURIDICA),
            CRBM_Categorias(nome="Empresa Filantrópica",  descricao="Empresa filantrópica de serviços biomédicos",        tipo_pessoa=TipoPessoa.JURIDICA),
            CRBM_Categorias(nome="Empresa Pública",       descricao="Empresa pública de serviços biomédicos",             tipo_pessoa=TipoPessoa.JURIDICA),
            CRBM_Categorias(nome="Empresa Tecnólogo",     descricao="Empresa de tecnologia em Biomedicina",               tipo_pessoa=TipoPessoa.JURIDICA),
        ]
        db.session.add_all(categorias)
        db.session.commit()
        print("[CRBM] Categorias iniciais inseridas.")

    # ── Configurações padrão de segurança ────────────────────────────────────
    _config_defaults = {
        "bloqueio_bots":  "true",   # bloqueia bots por padrão
        "bloqueio_geral": "false",  # não bloqueia humanos por padrão
    }
    for chave, valor in _config_defaults.items():
        if CRBM_ConfigSistema.query.filter_by(chave=chave).first() is None:
            db.session.add(CRBM_ConfigSistema(chave=chave, valor=valor))
    db.session.commit()
