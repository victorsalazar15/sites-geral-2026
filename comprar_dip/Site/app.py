from flask import Flask, render_template, redirect, jsonify, request, Response, url_for
import pymysql
import os
from urllib.parse import urlparse
from datetime import datetime

app = Flask(__name__)

# ==========================================================
# CONFIGURAÇÃO DE SITEMAP
# ==========================================================

SITEMAP_PAGES = [
    {"endpoint": "home_pt", "priority": "1.0", "changefreq": "daily"},
    {"endpoint": "contato_pt", "priority": "0.8", "changefreq": "monthly"},
    {"endpoint": "termos_pt", "priority": "0.5", "changefreq": "yearly"},
    {"endpoint": "politica_pt", "priority": "0.5", "changefreq": "yearly"},
]

app.config["TEMPLATES_AUTO_RELOAD"] = True

CDN_BASE = os.environ.get("CDN_BASE", "https://www.diretordiploma.com")

# ==========================================================
# FUNÇÃO AUXILIAR PARA GERAR URL DE FOTO
# ==========================================================
def build_foto_url(foto):
    if not foto:
        return ""

    parsed = urlparse(foto)

    # Se já for URL absoluta, mantém
    if parsed.scheme and parsed.netloc:
        return foto

    # Se for caminho relativo, monta com CDN_BASE
    return f"{CDN_BASE.rstrip('/')}/{foto.lstrip('/')}"

# ==========================================================
# CONFIGURAÇÃO DO BANCO
# ==========================================================

def get_db():
    return pymysql.connect(
        host='101.99.94.220',
        user='comprardiploma_registros',
        password='Scorpion@247866',
        database='comprardiploma_registros',
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )

@app.route('/favicon.ico')
def favicon():
    return redirect('/static/img/favicon-32x32.png')

# ==========================================================
# ROTAS PRINCIPAIS
# ==========================================================

@app.route("/")
def root():
    return redirect("/pt/")


@app.route("/pt/")
def home_pt():
    return render_template("pt/home.html")


@app.route("/pt/contato")
def contato_pt():
    return render_template("pt/contato.html")


@app.route("/pt/termos")
def termos_pt():
    return render_template("pt/termos.html")


@app.route("/pt/politica-privacidade")
def politica_pt():
    return render_template("pt/politica-privacidade.html")


# ==========================================================
# API - LISTAR ESPECIALISTAS
# ==========================================================

@app.route("/especialistas")
def listar_especialistas():
    try:
        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("""
                SELECT id, nome, foto, whatsapp, telegram, email
                FROM diretor_contatos
                WHERE inativado = 0
                ORDER BY id ASC
            """)
            especialistas = cursor.fetchall()
        db.close()

        # 🔥 BASE DINÂMICA (https://dominio.com)
        for c in especialistas:
            c["foto"] = build_foto_url(c.get("foto"))

        return jsonify(especialistas)

    except Exception as e:
        print("ERRO AO BUSCAR ESPECIALISTAS:", e)
        return jsonify([])


# ==========================================================
# API - ROUND ROBIN SIMPLES
# ==========================================================

@app.route("/especialista_rr")
def especialista_rr():
    try:
        ip = (request.headers.get('X-Forwarded-For') or '').split(',')[0].strip() or request.remote_addr or ''

        db = get_db()
        with db.cursor() as cursor:

            # 1️⃣ Verifica se IP já tem especialista fixado
            cursor.execute("""
                SELECT c.id, c.nome, c.foto, c.whatsapp, c.telegram, c.email
                FROM diretor_ip_especialistas e
                JOIN diretor_contatos c ON c.id = e.especialista_id
                WHERE e.ip = %s AND c.inativado = 0
                LIMIT 1
            """, (ip,))
            row = cursor.fetchone()

            if row:
                row["foto"] = build_foto_url(row.get("foto"))
                return jsonify(row)

            # 2️⃣ Busca todos ativos
            cursor.execute("""
                SELECT id
                FROM diretor_contatos
                WHERE inativado = 0
                ORDER BY id ASC
            """)
            ativos = [r["id"] for r in cursor.fetchall()]

            if not ativos:
                return jsonify({})

            # 3️⃣ Lock global para evitar colisão simultânea
            cursor.execute("SELECT GET_LOCK('rr_especialista_global', 5)")
            got = cursor.fetchone()
            tem_lock = bool(got and list(got.values())[0] == 1)

            try:
                # 4️⃣ Descobre último especialista usado globalmente
                cursor.execute(f"""
                    SELECT especialista_id
                    FROM diretor_ip_especialistas
                    WHERE especialista_id IN ({",".join(["%s"]*len(ativos))})
                    ORDER BY criado_em DESC
                    LIMIT 1
                """, ativos)

                last = cursor.fetchone()

                if last and last["especialista_id"] in ativos:
                    last_id = last["especialista_id"]
                    last_idx = ativos.index(last_id)
                    next_idx = (last_idx + 1) % len(ativos)
                else:
                    next_idx = 0

                esp_id = ativos[next_idx]

                # 5️⃣ Salva associação IP → especialista
                cursor.execute("""
                    INSERT INTO diretor_ip_especialistas (ip, especialista_id)
                    VALUES (%s, %s)
                """, (ip, esp_id))

                db.commit()

            finally:
                if tem_lock:
                    cursor.execute("SELECT RELEASE_LOCK('rr_especialista_global')")

            # 6️⃣ Retorna especialista escolhido
            cursor.execute("""
                SELECT id, nome, foto, whatsapp, telegram, email
                FROM diretor_contatos
                WHERE id = %s
                LIMIT 1
            """, (esp_id,))

            info = cursor.fetchone()

        if info:
            info["foto"] = build_foto_url(info.get("foto"))
            return jsonify(info)

        return jsonify({})

    except Exception as e:
        print("ERRO EM /especialista_rr:", e)
        return jsonify({})


# ==========================================================
# HANDLER 404
# ==========================================================

@app.errorhandler(404)
def page_not_found(e):
    return render_template("pt/404.html"), 404

# ==========================================================
# ROBOTS.TXT
# ==========================================================
@app.route("/robots.txt")
def robots():
    base = request.url_root.rstrip("/")
    return Response(
        f"""User-agent: *
Allow: /

Sitemap: {base}/sitemap.xml
""",
        mimetype="text/plain"
    )

# ==========================================================
# SITEMAP DINÂMICO PROFISSIONAL
# ==========================================================

@app.route("/sitemap.xml")
def sitemap():

    base = request.url_root.rstrip("/")
    today = datetime.now().date().strftime("%Y-%m-%d")

    url_entries = []

    for page in SITEMAP_PAGES:
        try:
            loc = f"{base}{url_for(page['endpoint'])}"
            url_entries.append(f"""
    <url>
        <loc>{loc}</loc>
        <lastmod>{today}</lastmod>
        <changefreq>{page['changefreq']}</changefreq>
        <priority>{page['priority']}</priority>
    </url>""")
        except Exception:
            continue

    sitemap_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{''.join(url_entries)}
</urlset>""".strip()

    response = Response(sitemap_xml, mimetype="application/xml")
    response.headers["X-Robots-Tag"] = "all"

    return response

# ==========================================================
# EXECUÇÃO
# ==========================================================

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5454,
        debug=True
    )
