"""
CRBM — Sistema de Serviços Online
Ponto de entrada da aplicação Flask
"""

import re
from flask import Flask, request, session, render_template
from config import Config
from models.database import db, seed_database
from routes.auth import auth_bp
from routes.main import main_bp
from routes.admin import admin_bp
from utils.email import mail


# Lista oficial de especialidades CRBM — fonte única para wizard, edição e exibição
ESPECIALIDADES = [
    "Aconselhamento Genético",
    "Acupuntura",
    "Análise Ambiental",
    "Análises Bromatológicas",
    "Análises Moleculares",
    "Auditoria",
    "Banco de Sangue",
    "Biofotônica",
    "Bioinformática",
    "Biologia Molecular",
    "Biomedicina Estética",
    "Bioquímica",
    "Citopatologia",
    "Docência e Pesquisa (Anatomia Humana)",
    "Docência e Pesquisa (Biofísica)",
    "Docência e Pesquisa (Embriologia)",
    "Docência e Pesquisa (Farmacologia)",
    "Docência e Pesquisa (Fisiologia)",
    "Docência e Pesquisa (Histologia Humana)",
    "Docência e Pesquisa (Patologia)",
    "Docência e Pesquisa (Psicobiologia)",
    "Docência e Pesquisa (Virologia)",
    "Estética",
    "Farmacologia",
    "Fisiologia do Esporte e da Prática do Exercício Físico",
    "Genética",
    "Gerontologia Biomédica",
    "Gestão das Tecnologias em Saúde",
    "Hematologia",
    "Hematologia (Mielograma)",
    "Histotecnologia",
    "Imagenologia",
    "Imunologia",
    "Microbiologia",
    "Microbiologia de Alimentos",
    "Monitoramento Neurofisiológico Transoperatório",
    "Parasitologia",
    "Patologia Clínica (Análises Clínicas)",
    "Perfusão Extracorpórea",
    "Pesquisa Clínica, Desenvolvimento de Produtos de Saúde e Inovação Tecnológica em Saúde",
    "Práticas Integrativas e Complementares em Saúde (Acupuntura)",
    "Práticas Integrativas e Complementares em Saúde (Antroposofia)",
    "Práticas Integrativas e Complementares em Saúde (Apiterapia)",
    "Práticas Integrativas e Complementares em Saúde (Aromaterapia)",
    "Práticas Integrativas e Complementares em Saúde (Arterapia / Arteterapia)",
    "Práticas Integrativas e Complementares em Saúde (Ayurveda)",
    "Práticas Integrativas e Complementares em Saúde (Biodança)",
    "Práticas Integrativas e Complementares em Saúde (Bioenergética)",
    "Práticas Integrativas e Complementares em Saúde (Constelação Familiar)",
    "Práticas Integrativas e Complementares em Saúde (Cromoterapia)",
    "Práticas Integrativas e Complementares em Saúde (Dança Circular)",
    "Práticas Integrativas e Complementares em Saúde (Fitoterapia)",
    "Práticas Integrativas e Complementares em Saúde (Geoterapia)",
    "Práticas Integrativas e Complementares em Saúde (Hipnoterapia)",
    "Práticas Integrativas e Complementares em Saúde (Homeopatia)",
    "Práticas Integrativas e Complementares em Saúde (Imposição de mãos)",
    "Práticas Integrativas e Complementares em Saúde (Meditação)",
    "Práticas Integrativas e Complementares em Saúde (Musicoterapia)",
    "Práticas Integrativas e Complementares em Saúde (Naturopatia)",
    "Práticas Integrativas e Complementares em Saúde (Osteopatia)",
    "Práticas Integrativas e Complementares em Saúde (Ozonioterapia)",
    "Práticas Integrativas e Complementares em Saúde (Quiropraxia)",
    "Práticas Integrativas e Complementares em Saúde (Reflexologia)",
    "Práticas Integrativas e Complementares em Saúde (Reiki)",
    "Práticas Integrativas e Complementares em Saúde (Shantala)",
    "Práticas Integrativas e Complementares em Saúde (Terapia Comunitária Integrativa)",
    "Práticas Integrativas e Complementares em Saúde (Terapia de Florais)",
    "Práticas Integrativas e Complementares em Saúde (Termalismo – Crenoterapia)",
    "Práticas Integrativas e Complementares em Saúde (Yoga)",
    "Radiologia",
    "Reprodução Humana",
    "Sanitarista",
    "Saúde Pública",
    "Toxicologia",
]


def _fmt_date(value, fmt='%d/%m/%Y'):
    """Filtro Jinja2: converte datetime, date ou string ISO (YYYY-MM-DD) → DD/MM/YYYY."""
    if not value:
        return '—'
    if hasattr(value, 'strftime'):
        return value.strftime(fmt)
    if isinstance(value, str):
        m = re.match(r'^(\d{4})-(\d{2})-(\d{2})$', value.strip())
        if m:
            return f"{m.group(3)}/{m.group(2)}/{m.group(1)}"
    return str(value) if value else '—'


def _date_val(value):
    """Filtro Jinja2 para value= de inputs: ISO→DD/MM/AAAA, vazio→'', outros→passthrough."""
    if not value:
        return ''
    if isinstance(value, str):
        v = value.strip()
        m = re.match(r'^(\d{4})-(\d{2})-(\d{2})$', v)
        if m:
            return f"{m.group(3)}/{m.group(2)}/{m.group(1)}"
        return v
    if hasattr(value, 'strftime'):
        return value.strftime('%d/%m/%Y')
    return str(value)

# Rotas que NUNCA são bloqueadas (login público + admin login + static + favicon)
_SEMPRE_LIVRE = ('/login', '/static/', '/favicon', '/admin/login')


def _registrar_acesso(app, ip, ua, path, metodo, is_bot_flag, bloqueado):
    """Registra o acesso no banco em contexto de aplicação."""
    try:
        from models.database import CRBM_AcessoLog
        # Ignora requisições a arquivos estáticos (muito volumoso)
        if path.startswith('/static/'):
            return
        log = CRBM_AcessoLog(
            ip=ip, user_agent=ua[:500] if ua else '',
            path=path[:400], metodo=metodo,
            is_bot=is_bot_flag, bloqueado=bloqueado,
        )
        with app.app_context():
            db.session.add(log)
            db.session.commit()
    except Exception:
        pass


def _middleware_seguranca(app):
    """
    Registra before_request no app:
    - Detecta bots
    - Verifica bloqueio geral / bloqueio de bots
    - Checa whitelist de IPs
    - Retorna HTTP 200 com página de orientação (nunca 301/302)
    - Usuários autenticados (session) sempre passam
    """
    from utils.bot_detector import is_bot, get_client_ip
    from models.database import CRBM_ConfigSistema, CRBM_IPWhitelist, CRBM_AcessoLog

    @app.before_request
    def verificar_acesso():
        path = request.path

        # 1. Arquivos estáticos e login: sempre livres
        if any(path.startswith(p) for p in _SEMPRE_LIVRE):
            return None

        # 2. Qualquer sessão autenticada passa: admin, profissional/empresa, ou solicitante pré-cadastro
        if session.get('usuario_id') or session.get('admin_logged_in') or session.get('pre_cad_id'):
            return None

        ip  = get_client_ip(request)
        ua  = request.headers.get('User-Agent', '')
        bot = is_bot(ua, dict(request.headers))

        # 3. Whitelist: IP liberado passa sempre
        na_whitelist = CRBM_IPWhitelist.query.filter_by(ip=ip).first() is not None
        if na_whitelist:
            _registrar_acesso(app, ip, ua, path, request.method, bot, False)
            return None

        # 4. Verifica configurações de bloqueio
        bloq_geral = CRBM_ConfigSistema.get('bloqueio_geral', 'false') == 'true'
        bloq_bots  = CRBM_ConfigSistema.get('bloqueio_bots',  'true')  == 'true'

        deve_bloquear = bloq_geral or (bloq_bots and bot)

        _registrar_acesso(app, ip, ua, path, request.method, bot, deve_bloquear)

        if deve_bloquear:
            # HTTP 200 — nunca 301/302
            return render_template('bloqueado.html'), 200

        return None


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    mail.init_app(app)

    # Filtros e variáveis globais Jinja2
    app.jinja_env.filters['fmt_date']  = _fmt_date
    app.jinja_env.filters['date_val']  = _date_val
    app.jinja_env.globals['ESPECIALIDADES'] = ESPECIALIDADES

    with app.app_context():
        db.create_all()      # Cria tabelas automaticamente
        seed_database()      # Popula dados iniciais se necessário

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp)

    _middleware_seguranca(app)

    return app


# Expõe 'app' no nível do módulo para o Gunicorn: gunicorn app:app
app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=4100)
