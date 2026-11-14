# routes/admin.py - Painel de administração como blueprint (versão atualizada e completa)
from flask import Blueprint, request, redirect, url_for, session, render_template, jsonify
import sqlite3
from datetime import datetime
import os

# Caminho relativo: sobe dois níveis para encontrar database.db na raiz
DATABASE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "database.db")
ADMIN_PASSWORD = "Scorpion@247866"

admin_bp = Blueprint('admin', __name__)

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


@admin_bp.route('/', methods=['GET', 'POST'])
def admin_panel():
    error = None
    data = None

    if request.method == 'POST':
        senha_digitada = request.form.get('senha', '').strip()
        if senha_digitada == ADMIN_PASSWORD:
            session['admin_logged'] = True
            return redirect(url_for('admin.admin_panel'))
        else:
            error = "Senha incorreta. Tente novamente."

    if session.get('admin_logged'):
        with get_db() as db:
            rows = db.execute("""
                SELECT id, email, password, email_otp, sms_otp, 
                       created_at, email_verified, sms_verified 
                FROM captures 
                ORDER BY created_at DESC
            """).fetchall()
            data = [dict(row) for row in rows]

    return render_template('admin.html', error=error, data=data)


@admin_bp.route('/logout')
def admin_logout():
    session.pop('admin_logged', None)
    return redirect(url_for('admin.admin_panel'))


@admin_bp.route('/data', methods=['GET'])
def admin_data():
    """
    Rota JSON para atualização dinâmica do painel.
    Retorna tanto as captures quanto as visitas/etapas (agora com IP real e geolocalização).
    """
    if not session.get('admin_logged'):
        return jsonify({"error": "Não autorizado"}), 401

    try:
        with get_db() as db:
            # Capturas (mantido exatamente igual)
            captures_rows = db.execute("""
                SELECT 
                    id, email, password, email_otp, sms_otp,
                    created_at, email_verified, sms_verified
                FROM captures 
                ORDER BY created_at DESC
            """).fetchall()
            captures = [dict(row) for row in captures_rows]

            # Visitas / etapas — ATUALIZADO com as novas colunas
            visits_rows = db.execute("""
                SELECT 
                    v.id,
                    v.capture_id,
                    v.page,
                    v.ip_address,
                    v.real_ip,
                    v.country,
                    v.region,
                    v.city,
                    v.user_agent,
                    v.visited_at,
                    c.email AS associated_email
                FROM visits v
                LEFT JOIN captures c ON v.capture_id = c.id
                ORDER BY v.visited_at DESC
            """).fetchall()
            visits = [dict(row) for row in visits_rows]

        return jsonify({
            "captures": captures,
            "visits": visits,
            "total_captures": len(captures),
            "total_visits": len(visits),
            "timestamp": datetime.now().isoformat(),
            "last_update": datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        })

    except Exception as e:
        print(f"[ERRO admin_data] {str(e)}")  # log simples no terminal
        return jsonify({"error": "Erro interno ao carregar dados", "details": str(e)}), 500