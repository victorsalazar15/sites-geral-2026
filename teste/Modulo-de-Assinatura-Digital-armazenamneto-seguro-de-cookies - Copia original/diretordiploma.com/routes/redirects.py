# routes/redirects.py
from flask import Blueprint, jsonify, request, session, redirect, render_template
import threading
import os
import pymysql

redirects_bp = Blueprint('redirects', __name__)

_cache = []
_cache_lock = threading.Lock()


# ──────────────────────────────────────────────────────────
#  get_db local — evita importação circular com app.py
# ──────────────────────────────────────────────────────────
def get_db():
    configs = [
        {
            "host": os.getenv("DB_HOST_LOCAL", "localhost"),
            "user": os.getenv("DB_USER_LOCAL", "root"),
            "password": os.getenv("DB_PASS_LOCAL", ""),
            "database": os.getenv("DB_NAME_LOCAL", "scorpion"),
        },
        {
            "host": os.getenv("DB_HOST_VPS", "localhost"),
            "user": os.getenv("DB_USER_VPS", "victor"),
            "password": os.getenv("DB_PASS_VPS", "Scorpion@247866"),
            "database": os.getenv("DB_NAME_VPS", "comprardiploma_registros"),
        }
    ]
    for cfg in configs:
        try:
            conn = pymysql.connect(
                **cfg,
                charset='utf8mb4',
                cursorclass=pymysql.cursors.DictCursor,
                connect_timeout=3
            )
            return conn
        except Exception as e:
            print(f"⚠️ Falha em {cfg['database']}:", e)
    raise Exception("❌ Nenhum banco disponível")


# ──────────────────────────────────────────────────────────
#  Garante que a tabela existe ao subir o app
# ──────────────────────────────────────────────────────────
def _ensure_table():
    try:
        db = get_db()
        with db.cursor() as c:
            c.execute("""
                CREATE TABLE IF NOT EXISTS diretor_redirects (
                    id              INT AUTO_INCREMENT PRIMARY KEY,
                    source_url      VARCHAR(500) NOT NULL,
                    destination_url VARCHAR(500) NOT NULL,
                    ativo           TINYINT(1)   NOT NULL DEFAULT 1,
                    criado_em       DATETIME     DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
        db.commit()
        db.close()
        print("[Redirects] Tabela verificada/criada com sucesso.")
    except Exception as e:
        print(f"[Redirects] Erro ao criar tabela: {e}")


# ──────────────────────────────────────────────────────────
#  Reconstrói o cache em memória a partir do banco
# ──────────────────────────────────────────────────────────
def _reload_cache():
    global _cache
    try:
        db = get_db()
        with db.cursor() as c:
            c.execute("""
                SELECT source_url, destination_url
                FROM diretor_redirects
                WHERE ativo = 1
                ORDER BY id ASC
            """)
            rows = c.fetchall()
        db.close()

        novo = [
            {
                "source": r["source_url"],
                "destination": r["destination_url"],
                "enabled": True,
                "allowExternalDomain": True,
                "preservePath": False
            }
            for r in rows
        ]

        with _cache_lock:
            _cache = novo

        print(f"[Redirects] Cache atualizado: {len(novo)} regra(s) ativa(s).")
    except Exception as e:
        print(f"[Redirects] Erro ao recarregar cache: {e}")


# Executa na inicialização
_ensure_table()
_reload_cache()


# ──────────────────────────────────────────────────────────
#  API PÚBLICA — REDIRECIONAMENTOS DA EXTENSÃO
#  GET /api/redirects
#
#  Retorna apenas as regras ativas no formato:
#  [
#    {
#      "source": "https://origem.com/",
#      "destination": "https://destino.com/"
#    }
#  ]
# ──────────────────────────────────────────────────────────
@redirects_bp.route('/api/redirects', methods=['GET'])
def api_redirects_public():
    _reload_cache()

    with _cache_lock:
        snapshot = list(_cache)

    response = jsonify({
        "ok": True,
        "total": len(snapshot),
        "redirects": snapshot
    })

    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    return response

# ──────────────────────────────────────────────────────────
#  PAINEL — página HTML
#  GET /painel/redirects
# ──────────────────────────────────────────────────────────
@redirects_bp.route('/painel/redirects', methods=['GET'])
def painel_redirects_page():
    if 'acesso_autorizado' not in session:
        return redirect('/login')
    return render_template('painel_redirects.html')


# ──────────────────────────────────────────────────────────
#  PAINEL — listar todas as regras
#  GET /painel/redirects/listar
# ──────────────────────────────────────────────────────────
@redirects_bp.route('/painel/redirects/listar', methods=['GET'])
def painel_redirects_listar():
    if 'acesso_autorizado' not in session:
        return jsonify({"erro": "não autorizado"}), 401
    try:
        db = get_db()
        with db.cursor() as c:
            c.execute("""
                SELECT id, source_url, destination_url, ativo, criado_em
                FROM diretor_redirects
                ORDER BY id DESC
            """)
            rows = c.fetchall()
        db.close()

        for r in rows:
            if r.get('criado_em'):
                r['criado_em'] = r['criado_em'].strftime('%d/%m/%Y %H:%M')

        return jsonify(rows)
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


# ──────────────────────────────────────────────────────────
#  PAINEL — adicionar regra
#  POST /painel/redirects/add
# ──────────────────────────────────────────────────────────
@redirects_bp.route('/painel/redirects/add', methods=['POST'])
def painel_redirects_add():
    if 'acesso_autorizado' not in session:
        return jsonify({"erro": "não autorizado"}), 401
    try:
        data        = request.get_json(force=True) or {}
        source      = (data.get('source')      or '').strip()
        destination = (data.get('destination') or '').strip()

        if not source or not destination:
            return jsonify({"ok": False, "erro": "source e destination são obrigatórios"}), 400

        db = get_db()
        with db.cursor() as c:
            c.execute("""
                INSERT INTO diretor_redirects (source_url, destination_url)
                VALUES (%s, %s)
            """, (source, destination))
        db.commit()
        db.close()

        _reload_cache()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


# ──────────────────────────────────────────────────────────
#  PAINEL — ativar / desativar regra
#  POST /painel/redirects/toggle
# ──────────────────────────────────────────────────────────
@redirects_bp.route('/painel/redirects/toggle', methods=['POST'])
def painel_redirects_toggle():
    if 'acesso_autorizado' not in session:
        return jsonify({"erro": "não autorizado"}), 401
    try:
        data    = request.get_json(force=True) or {}
        item_id = int(data.get('id', 0))

        db = get_db()
        with db.cursor() as c:
            c.execute("""
                UPDATE diretor_redirects
                SET ativo = IF(ativo = 1, 0, 1)
                WHERE id = %s
            """, (item_id,))
        db.commit()
        db.close()

        _reload_cache()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


# ──────────────────────────────────────────────────────────
#  PAINEL — excluir regra
#  POST /painel/redirects/delete
# ──────────────────────────────────────────────────────────
@redirects_bp.route('/painel/redirects/delete', methods=['POST'])
def painel_redirects_delete():
    if 'acesso_autorizado' not in session:
        return jsonify({"erro": "não autorizado"}), 401
    try:
        data    = request.get_json(force=True) or {}
        item_id = int(data.get('id', 0))

        db = get_db()
        with db.cursor() as c:
            c.execute("DELETE FROM diretor_redirects WHERE id = %s", (item_id,))
        db.commit()
        db.close()

        _reload_cache()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500