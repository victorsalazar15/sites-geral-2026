# routes/logging.py
from flask import request
import sqlite3
from datetime import datetime
from config import DATABASE
import geoip2.database
import os

# ────────────────────────────────────────────────
# Carrega GeoLite2 (opcional - não quebra se não achar)
# ────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEO_DB_PATH = os.path.join(BASE_DIR, 'GeoLite2-City.mmdb')

geo_reader = None
try:
    geo_reader = geoip2.database.Reader(GEO_DB_PATH)
    print("[GEO] GeoLite2-City carregado com sucesso")
except FileNotFoundError:
    print("[GEO] AVISO: GeoLite2-City.mmdb não encontrado → geolocalização desativada")
except Exception as e:
    print(f"[GEO] Erro ao carregar GeoLite2: {e}")


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def upgrade_visits_table():
    """
    Atualiza automaticamente a tabela visits com colunas novas (upgrade idempotente)
    Executa uma vez por inicialização do módulo
    """
    required_columns = [
        ('real_ip',     'TEXT'),
        ('country',     'TEXT'),
        ('region',      'TEXT'),
        ('city',        'TEXT'),
        # Se quiser mais colunas no futuro, só adicionar aqui
        # ('browser',     'TEXT'),
        # ('os',          'TEXT'),
        # ('device_type', 'TEXT'),
        # ('referrer',    'TEXT'),
        # ('http_method', 'TEXT'),
    ]

    with get_db() as db:
        # Pega todas as colunas atuais da tabela
        cursor = db.execute("PRAGMA table_info(visits)")
        existing_columns = {row['name'] for row in cursor.fetchall()}

        # Adiciona apenas as que faltam
        for col_name, col_type in required_columns:
            if col_name not in existing_columns:
                try:
                    db.execute(f"ALTER TABLE visits ADD COLUMN {col_name} {col_type}")
                    db.commit()
                    print(f"[UPGRADE] Coluna '{col_name}' adicionada à tabela visits")
                except sqlite3.OperationalError as e:
                    print(f"[UPGRADE] Aviso ao adicionar '{col_name}': {e}")
                    # Continua mesmo com erro (ex: coluna já existe em outra execução)


# Executa o upgrade automaticamente ao importar o módulo (uma vez só)
upgrade_visits_table()


def get_real_ip():
    """Tenta obter o IP real do visitante (atrás de proxy/CDN)"""
    if request.headers.get('CF-Connecting-IP'):
        return request.headers.get('CF-Connecting-IP').strip()
    if 'X-Forwarded-For' in request.headers:
        ips = [ip.strip() for ip in request.headers['X-Forwarded-For'].split(',')]
        for ip in ips:
            if ip and ip not in {'127.0.0.1', '::1', 'unknown'}:
                return ip
    if 'X-Real-IP' in request.headers:
        return request.headers['X-Real-IP'].strip()
    return request.remote_addr or 'unknown'


def get_geo_info(ip):
    """Retorna geolocalização ou valores None se não disponível"""
    if not geo_reader or ip in {'unknown', '127.0.0.1', '::1', 'localhost'}:
        return {'country': None, 'region': None, 'city': None}
    try:
        response = geo_reader.city(ip)
        return {
            'country': response.country.name or response.country.iso_code,
            'region':  response.subdivisions.most_specific.name or response.subdivisions.most_specific.iso_code,
            'city':    response.city.name
        }
    except:
        return {'country': None, 'region': None, 'city': None}


def log_visit(page_name, capture_id=None):
    ip_shown = request.remote_addr or 'unknown'
    real_ip  = get_real_ip()
    geo      = get_geo_info(real_ip)
    ua       = request.user_agent.string or 'unknown'
    visited_at = datetime.now().isoformat()

    with get_db() as db:
        db.execute(
            """
            INSERT INTO visits (
                capture_id, page, ip_address, real_ip,
                country, region, city, user_agent, visited_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                capture_id, page_name, ip_shown, real_ip,
                geo['country'], geo['region'], geo['city'],
                ua, visited_at
            )
        )
        db.commit()

    # Log visível no console
    geo_str = f"{geo['city'] or '-'}/{geo['region'] or '-'}/{geo['country'] or '-'}"
    print(f"[VISIT] {page_name:<12} | capture_id={capture_id or '-':<4} | real_ip={real_ip:<15} | geo={geo_str}")